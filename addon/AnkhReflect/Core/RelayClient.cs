// Outbound WebSocket client to Paytience wss://<app>/api/ankh/ws (docs/ANKHREFLECT_SPEC.md).
// hello(instanceId) -> history (chunks of <= 200 fills) -> {ping every 10 s, pong to the app's 5 s ping, dead-socket watchdog (15 s silent → reconnect), pnl every <= 5 s, fill pushes, command replies}. Reconnects with backoff.
// Close codes 4401 (wrong secret), 4403 (no secret saved in Paytience), 4409 (another add-on connected) are FINAL:
// reconnecting cannot fix them, so the client stops and says why (4409 right after our own drop is retried, see StaleRetries).
// 4410 = Paytience replaced this socket with a newer one from the same add-on process (same instanceId): retryable.
// Every frame after hello leaves through ONE FIFO queue drained by one writer task (fills in order). The token is never logged.
using System;
using System.Collections.Generic;
using System.Net;
using System.Net.WebSockets;
using System.Text;
using System.Threading;
using System.Threading.Tasks;

namespace AnkhReflect.Core
{
    public enum RelayState { Idle, Connecting, Connected, Waiting, Stopped }

    public sealed class RelayOptions
    {
        public Uri Url;
        public string Token;
        public string Version = "0.1.0";
        public TimeSpan PingEvery = TimeSpan.FromSeconds(10);
        public TimeSpan PnlEvery = TimeSpan.FromSeconds(5);
        public TimeSpan BackoffMin = TimeSpan.FromSeconds(1);
        public TimeSpan BackoffMax = TimeSpan.FromSeconds(30);
        public int MaxFrameBytes = 1000000;
        /// <summary>After OUR connection dropped, Paytience may still hold the dead socket for a while and answer 4409
        /// to the reconnect. That is not a second add-on: retry this many times, StaleDelay apart, before stopping.</summary>
        public int StaleRetries = 10; // server replaces a link silent for 15 s → 10 × 2 s covers it (same instanceId: replaced at once)
        public TimeSpan StaleDelay = TimeSpan.FromSeconds(2);
        /// <summary>Random per add-on process; sent in hello so the app can replace our own stale socket at once.</summary>
        public string InstanceId = RelayClient.ProcessInstanceId;
        /// <summary>Outbound queue bound (frames). Overflow drops P&amp;L only; a fill that does not fit aborts the socket.</summary>
        public int QueueCapacity = 5000;
        /// <summary>No frame received for this long (the app pings every 5 s) = dead socket: abort and reconnect.</summary>
        public TimeSpan DeadAfter = TimeSpan.FromSeconds(15);
        /// <summary>Reconnect backoff is spread by ±Jitter (0.2 = ±20 %) so many restarts do not retry in lockstep.</summary>
        public double Jitter = 0.2;
    }

    public sealed class RelayClient
    {
        public static readonly int[] FatalCloseCodes = { 4401, 4403, 4409 };
        public const int ReplacedCloseCode = 4410;
        public static readonly string ProcessInstanceId = Guid.NewGuid().ToString("N");

        readonly RelayOptions _o;
        readonly IBroker _broker;
        readonly CommandDispatcher _disp;
        readonly Action<string> _log;
        readonly SemaphoreSlim _sendLock = new SemaphoreSlim(1, 1);
        ClientWebSocket _ws;
        long _lastRxTicks;
        volatile bool _appPings; // set once the app pings on this connection; an older app never pings, so the watchdog stays off
        static readonly Random _rng = new Random();
        static readonly object _rngLock = new object();

        public RelayState State { get; private set; }
        /// <summary>Human-readable status for the settings window (never contains the token).</summary>
        public string StatusText { get; private set; }
        public int FatalCode { get; private set; }
        public int Connects { get; private set; }
        public int WatchdogAborts { get; private set; }
        public int OverflowAborts { get; private set; }
        public event Action<RelayState, string> StatusChanged;

        public RelayClient(RelayOptions options, IBroker broker, CommandDispatcher dispatcher, Action<string> log)
        {
            if (options.Url == null) throw new ArgumentException("url");
            if (string.IsNullOrEmpty(options.Token)) throw new ArgumentException("token");
            string scheme = options.Url.Scheme;
            bool loop = options.Url.IsLoopback;
            if (!(scheme == "wss" || (scheme == "ws" && loop)))
                throw new ArgumentException("server URL must be wss:// (ws:// only for localhost tests)");
            _o = options; _broker = broker; _disp = dispatcher; _log = log ?? (s => { });
            State = RelayState.Idle; StatusText = "Not started";
        }

        public static string FatalReason(int code)
        {
            switch (code)
            {
                case 4401: return "Paytience refused the pairing secret (4401): it does not match. Fix the secret in the AnkhReflect settings or on the Connections page.";
                case 4403: return "Paytience has no AnkhReflect secret saved (4403). Save one on the Connections page first.";
                case 4409: return "Another AnkhReflect add-on is already connected to Paytience (4409). Close the other NinjaTrader first.";
                default: return "Closed by Paytience (" + code + ")";
            }
        }

        void Set(RelayState s, string text)
        {
            State = s; StatusText = text;
            _log(text);
            Action<RelayState, string> h = StatusChanged;
            if (h != null) { try { h(s, text); } catch (Exception) { } }
        }

        public bool IsConnected { get { return State == RelayState.Connected; } }

        /// <summary>Test hook / "reconnect now": drops the socket without a close handshake. The run loop reconnects.</summary>
        public void AbortConnection()
        {
            ClientWebSocket w = _ws;
            if (w != null) { try { w.Abort(); } catch (Exception) { } }
        }

        public async Task RunAsync(CancellationToken ct)
        {
            int attempt = 0, stale = 0;
            bool hadStable = false; // a connection that lasted a while: the server really accepted us once
            while (!ct.IsCancellationRequested)
            {
                DateTime started = DateTime.UtcNow;
                int closeCode = 0;
                string err = null;
                try { closeCode = await ConnectOnceAsync(ct).ConfigureAwait(false); }
                catch (OperationCanceledException) when (ct.IsCancellationRequested) { break; }
                catch (Exception e) { err = e.GetType().Name + ": " + e.Message; }

                if (closeCode != 4409 && DateTime.UtcNow - started > TimeSpan.FromSeconds(2)) hadStable = true;
                if (closeCode == 4409 && hadStable && stale < _o.StaleRetries)
                {
                    stale++;
                    Set(RelayState.Waiting, "Paytience still holds the old connection (4409); retry " + stale + "/" + _o.StaleRetries + " ...");
                    try { await Task.Delay(_o.StaleDelay, ct).ConfigureAwait(false); }
                    catch (OperationCanceledException) { break; }
                    continue;
                }
                if (closeCode != 4409) stale = 0;
                if (Array.IndexOf(FatalCloseCodes, closeCode) >= 0)
                {
                    FatalCode = closeCode;
                    Set(RelayState.Stopped, FatalReason(closeCode));
                    return;
                }
                if (DateTime.UtcNow - started > TimeSpan.FromSeconds(30)) attempt = 0;
                double u;
                lock (_rngLock) u = _rng.NextDouble();
                double ms = BackoffMs(_o, attempt, u);
                attempt++;
                Set(RelayState.Waiting, "Disconnected" + (err != null ? " (" + err + ")" : closeCode != 0 ? " (close " + closeCode + ")" : "")
                    + "; retrying in " + (int)(ms / 1000.0 + 0.5) + " s. New entries are refused by Paytience meanwhile.");
                try { await Task.Delay(TimeSpan.FromMilliseconds(ms), ct).ConfigureAwait(false); }
                catch (OperationCanceledException) { break; }
            }
            Set(RelayState.Stopped, "Stopped");
        }

        /// <summary>Exponential backoff capped at BackoffMax, spread by ±Jitter. u in [0,1) (random in use, fixed in tests).</summary>
        public static double BackoffMs(RelayOptions o, int attempt, double u)
        {
            double ms = Math.Min(o.BackoffMax.TotalMilliseconds, o.BackoffMin.TotalMilliseconds * Math.Pow(2, Math.Min(attempt, 10)));
            double j = Math.Max(0.0, Math.Min(0.5, o.Jitter));
            return Math.Max(0.0, ms * (1.0 + j * (2.0 * u - 1.0)));
        }

        async Task<int> ConnectOnceAsync(CancellationToken ct)
        {
            Set(RelayState.Connecting, "Connecting to " + _o.Url.Host + " ...");
            var ws = new ClientWebSocket();
            ws.Options.KeepAliveInterval = TimeSpan.FromSeconds(20);
            var conn = CancellationTokenSource.CreateLinkedTokenSource(ct);
            var q = new OutQueue(_o.QueueCapacity);
            Action<FillEvent> onFill = f => Push(ws, q, Json.Write(Wire.Fill(f, true)));
            Action<PnlEvent> onPnl = p => q.EnqueuePnl(p.Account, Json.Write(Wire.Pnl(p)));
            bool subscribed = false;
            var loops = new List<Task>();
            try
            {
                DisableNagle();
                await ws.ConnectAsync(_o.Url, conn.Token).ConfigureAwait(false);
                _ws = ws;
                await SendAsync(ws, Wire.Hello(_o.Token, _o.Version, _broker.AccountNames(), _o.InstanceId), conn.Token).ConfigureAwait(false);
                // Subscribe BEFORE reading history so a fill in between is not lost (Paytience dedups by executionId).
                _broker.FillReceived += onFill; _broker.PnlUpdated += onPnl; subscribed = true;
                foreach (string h in Wire.HistoryChunks(_broker.SessionFills()))
                    await SendAsync(ws, h, conn.Token).ConfigureAwait(false);
                loops.Add(Task.Run(() => WriterLoop(ws, q, conn.Token)));
                Interlocked.Exchange(ref _lastRxTicks, DateTime.UtcNow.Ticks);
                _appPings = false;
                Connects++;
                Set(RelayState.Connected, "Connected to Paytience");
                loops.Add(Task.Run(() => PingLoop(ws, q, conn.Token)));
                loops.Add(Task.Run(() => PnlLoop(q, conn.Token)));
                loops.Add(Task.Run(() => WatchdogLoop(ws, conn.Token)));
                return await ReceiveLoop(ws, q, conn.Token).ConfigureAwait(false);
            }
            finally
            {
                if (subscribed) { _broker.FillReceived -= onFill; _broker.PnlUpdated -= onPnl; }
                conn.Cancel();
                try { await Task.WhenAll(loops).ConfigureAwait(false); } catch (Exception) { }
                if (ReferenceEquals(_ws, ws)) _ws = null;
                ws.Dispose();
                conn.Dispose();
            }
        }

        async Task<int> ReceiveLoop(ClientWebSocket ws, OutQueue q, CancellationToken ct)
        {
            var buf = new byte[16384];
            var ms = new System.IO.MemoryStream();
            while (true)
            {
                WebSocketReceiveResult r = await ws.ReceiveAsync(new ArraySegment<byte>(buf), ct).ConfigureAwait(false);
                Interlocked.Exchange(ref _lastRxTicks, DateTime.UtcNow.Ticks);
                if (r.MessageType == WebSocketMessageType.Close)
                {
                    int code = r.CloseStatus.HasValue ? (int)r.CloseStatus.Value : 0;
                    try { await ws.CloseOutputAsync(WebSocketCloseStatus.NormalClosure, "bye", CancellationToken.None).ConfigureAwait(false); } catch (Exception) { }
                    return code;
                }
                ms.Write(buf, 0, r.Count);
                if (ms.Length > _o.MaxFrameBytes) { _log("Oversized frame dropped"); ms.SetLength(0); continue; }
                if (!r.EndOfMessage) continue;
                string text = Encoding.UTF8.GetString(ms.ToArray());
                ms.SetLength(0);
                if (r.MessageType != WebSocketMessageType.Text) continue;
                string pong = Wire.Pong(text);
                if (pong != null)
                {
                    _appPings = true;
                    Push(ws, q, pong);
                    continue;
                }
                // Each command runs on its own task so a slow broker call never blocks the socket.
                // A reply that cannot be sent (socket gone) is dropped: Paytience then treats the mutation as UNCONFIRMED
                // and reconciles. Nothing is ever re-sent or re-run here.
                Task pending = Task.Run(async () =>
                {
                    string reply = await _disp.HandleAsync(text).ConfigureAwait(false);
                    if (reply == null) return;
                    Push(ws, q, reply); // queued behind the fills it caused; if the socket dies first the reply is lost and
                                        // Paytience treats the mutation as UNCONFIRMED. Nothing is ever re-sent or re-run here.
                });
            }
        }

        async Task PingLoop(ClientWebSocket ws, OutQueue q, CancellationToken ct)
        {
            try
            {
                while (!ct.IsCancellationRequested)
                {
                    await Task.Delay(_o.PingEvery, ct).ConfigureAwait(false);
                    Push(ws, q, "{\"type\":\"ping\"}");
                }
            }
            catch (Exception) { /* connection ending: the receive loop reports it */ }
        }

        async Task WatchdogLoop(ClientWebSocket ws, CancellationToken ct)
        {
            // Half-open TCP (PC slept, Wi-Fi switched) never raises on receive: abort so RunAsync reconnects.
            TimeSpan tick = TimeSpan.FromMilliseconds(Math.Max(50, Math.Min(1000, _o.DeadAfter.TotalMilliseconds / 5)));
            try
            {
                while (!ct.IsCancellationRequested)
                {
                    await Task.Delay(tick, ct).ConfigureAwait(false);
                    if (!_appPings) continue; // mixed versions: an app without pings must not cause a reconnect every 15 s
                    long last = Interlocked.Read(ref _lastRxTicks);
                    if (DateTime.UtcNow - new DateTime(last, DateTimeKind.Utc) > _o.DeadAfter)
                    {
                        WatchdogAborts++;
                        _log("No frame from Paytience for " + (int)_o.DeadAfter.TotalSeconds + " s: dead connection, reconnecting");
                        try { ws.Abort(); } catch (Exception) { }
                        return;
                    }
                }
            }
            catch (Exception) { }
        }

        async Task PnlLoop(OutQueue q, CancellationToken ct)
        {
            try
            {
                while (!ct.IsCancellationRequested)
                {
                    try
                    {
                        foreach (PnlEvent p in _broker.PnlSnapshot())
                            q.EnqueuePnl(p.Account, Json.Write(Wire.Pnl(p)));
                    }
                    catch (OperationCanceledException) { throw; }
                    catch (Exception e) { _log("P&L read failed: " + e.Message); } // loud, but keep the link
                    await Task.Delay(_o.PnlEvery, ct).ConfigureAwait(false);
                }
            }
            catch (Exception) { }
        }

        /// <summary>Queues a non-P&amp;L frame. Never dropped: if the queue is full the socket is aborted, the run loop
        /// reconnects and the history replay carries every session fill again (Paytience dedups by executionId).</summary>
        void Push(ClientWebSocket ws, OutQueue q, string frame)
        {
            if (q.Enqueue(frame)) return;
            OverflowAborts++;
            _log("Outbound queue full: dropping the connection so the reconnect replays history");
            try { ws.Abort(); } catch (Exception) { }
        }

        async Task WriterLoop(ClientWebSocket ws, OutQueue q, CancellationToken ct)
        {
            // The ONE writer of this connection: frames leave in the order they were queued.
            try
            {
                while (!ct.IsCancellationRequested)
                {
                    string frame = await q.DequeueAsync(ct).ConfigureAwait(false);
                    await SendAsync(ws, frame, ct).ConfigureAwait(false);
                }
            }
            catch (Exception) { /* connection ending: the receive loop reports it; history replays on reconnect */ }
        }

        static void DisableNagle()
        {
            // Small frames (fills, replies) must not wait for Nagle's 200 ms coalescing. Honoured on .NET Framework 4.8
            // (NinjaTrader); a no-op on .NET 8 (sockets there already send immediately for WebSockets).
#pragma warning disable 0618, SYSLIB0014
            try { ServicePointManager.UseNagleAlgorithm = false; } catch (Exception) { }
#pragma warning restore 0618, SYSLIB0014
        }

        async Task SendAsync(ClientWebSocket ws, string text, CancellationToken ct)
        {
            byte[] b = Encoding.UTF8.GetBytes(text);
            await _sendLock.WaitAsync(ct).ConfigureAwait(false);
            try
            {
                if (ws.State != WebSocketState.Open) throw new InvalidOperationException("socket not open");
                await ws.SendAsync(new ArraySegment<byte>(b), WebSocketMessageType.Text, true, ct).ConfigureAwait(false);
            }
            finally { _sendLock.Release(); }
        }
    }
}
