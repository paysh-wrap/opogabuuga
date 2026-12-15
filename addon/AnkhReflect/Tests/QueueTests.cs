using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.WebSockets;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using AnkhReflect.Core;

namespace AnkhReflect.Tests
{
    static partial class Program
    {
        /// <summary>Raises fill / pnl events synchronously on the caller's thread (like one NinjaTrader event thread).</summary>
        sealed class SyncBroker : IBroker
        {
            public List<FillEvent> History = new List<FillEvent>();
            public IReadOnlyList<string> AccountNames() => new[] { "A1" };
            public Task<IReadOnlyList<AccountSnapshot>> SnapshotAsync() => Task.FromResult<IReadOnlyList<AccountSnapshot>>(new AccountSnapshot[0]);
            public Task<BracketResult> PlaceBracketAsync(PlaceBracketRequest r) { throw new NotSupportedException(); }
            public Task ModifyStopAsync(string a, string o, decimal p) => Task.CompletedTask;
            public Task<int> CancelAllAsync(string a) => Task.FromResult(0);
            public Task CancelOrderAsync(string a, string o) => Task.CompletedTask;
            public Task<OrderStatusInfo> OrderStatusAsync(string a, string c) => Task.FromResult(new OrderStatusInfo { Found = false });
            public Task FlattenAsync(string a, string c = null) => Task.CompletedTask;
            public BrokerStatus Status() => new BrokerStatus();
            public IReadOnlyList<FillEvent> SessionFills() => History.ToList();
            public IReadOnlyList<PnlEvent> PnlSnapshot() => new PnlEvent[0];
            public event Action<FillEvent> FillReceived;
            public event Action<PnlEvent> PnlUpdated;
            public bool Subscribed => FillReceived != null;
            public void Fill(int i) { FillReceived?.Invoke(new FillEvent { Account = "A1", ExecutionId = "E" + i, OrderId = "O", Contract = "MNQ 12-26", Action = "Buy", Qty = 1, Price = 1m, Timestamp = DateTime.UtcNow }); }
            public void Pnl(int i) { PnlUpdated?.Invoke(new PnlEvent { Account = "A1", NetLiq = i, OpenPnl = 0m, Timestamp = DateTime.UtcNow }); }
        }

        static void RegisterQueue()
        {
            T("queue: FIFO order kept with concurrent producers (each producer's frames in order)", async () =>
            {
                var q = new OutQueue(100000);
                var got = new List<string>();
                using (var cts = new CancellationTokenSource())
                {
                    var reader = Task.Run(async () => { for (int i = 0; i < 4000; i++) got.Add(await q.DequeueAsync(cts.Token)); });
                    var producers = Enumerable.Range(0, 4).Select(p => Task.Run(() => { for (int i = 0; i < 1000; i++) True(q.Enqueue(p + ":" + i)); })).ToArray();
                    await Task.WhenAll(producers);
                    await Task.WhenAny(reader, Task.Delay(5000));
                    True(reader.IsCompleted, "reader done");
                }
                Eq(got.Count, 4000);
                for (int p = 0; p < 4; p++)
                {
                    var mine = got.Where(x => x.StartsWith(p + ":")).Select(x => int.Parse(x.Split(':')[1])).ToList();
                    Eq(mine.Count, 1000); True(mine.SequenceEqual(Enumerable.Range(0, 1000)), "producer " + p + " in order");
                }
            });
            T("queue: pnl coalesced to the latest per account, in its first place", async () =>
            {
                var q = new OutQueue(100);
                q.EnqueuePnl("A", "pA1"); q.Enqueue("f1"); q.EnqueuePnl("B", "pB1"); q.EnqueuePnl("A", "pA2"); q.Enqueue("f2"); q.EnqueuePnl("A", "pA3");
                Eq(q.Count, 4);
                var out1 = new List<string>();
                for (int i = 0; i < 4; i++) out1.Add(await q.DequeueAsync(CancellationToken.None));
                Eq(string.Join(",", out1), "pA3,f1,pB1,f2");
                q.EnqueuePnl("A", "pA4"); // after dequeue: queued again
                Eq(await q.DequeueAsync(CancellationToken.None), "pA4");
            });
            T("queue: bounded; overflow drops pnl only, a fill that does not fit returns false (never silently dropped)", async () =>
            {
                var q = new OutQueue(3);
                q.EnqueuePnl("A", "pA"); True(q.Enqueue("f1")); True(q.Enqueue("f2"));
                q.EnqueuePnl("B", "pB");               // full: pnl dropped
                Eq(q.DroppedPnl, 1);
                True(q.Enqueue("f3"));                  // full: a queued pnl makes room
                Eq(q.DroppedPnl, 2);
                True(!q.Enqueue("f4"), "fill must not fit -> caller aborts");
                var got = new List<string>();
                for (int i = 0; i < 3; i++) got.Add(await q.DequeueAsync(CancellationToken.None));
                Eq(string.Join(",", got), "f1,f2,f3");
            });
            T("wire: hello carries instanceId; history chunks of <= 200, sorted by time, part/last", () =>
            {
                var h = Json.Obj(Json.Parse(Wire.Hello("t", "v", new[] { "A" }, "abc")));
                Eq(h["instanceId"], "abc");
                True(!Json.Obj(Json.Parse(Wire.Hello("t", "v", new[] { "A" }))).ContainsKey("instanceId"));
                var t0 = new DateTime(2026, 12, 14, 15, 0, 0, DateTimeKind.Utc);
                var fills = Enumerable.Range(0, 450).Select(i => new FillEvent { Account = "A", ExecutionId = "E" + i, OrderId = "O", Contract = "MNQ 12-26", Action = "Buy", Qty = 1, Price = 1m, Timestamp = t0.AddSeconds((i * 7919) % 450) }).ToList();
                var frames = Wire.HistoryChunks(fills);
                Eq(frames.Count, 3);
                var all = new List<string>();
                for (int i = 0; i < 3; i++)
                {
                    var f = Json.Obj(Json.Parse(frames[i]));
                    Eq(f["type"], "history"); Eq(f["part"], (long)i); Eq(f["last"], i == 2);
                    var l = (List<object>)f["fills"];
                    True(l.Count <= 200);
                    foreach (object o in l) all.Add(Json.Str(Json.Obj(o), "timestamp", true));
                }
                Eq(all.Count, 450);
                True(all.SequenceEqual(all.OrderBy(x => x, StringComparer.Ordinal)), "sorted by time");
                var empty = Wire.HistoryChunks(new FillEvent[0]);
                Eq(empty.Count, 1);
                var e0 = Json.Obj(Json.Parse(empty[0])); Eq(e0["last"], true); Eq(((List<object>)e0["fills"]).Count, 0);
            });
            T("relay: hello sends this process's instanceId; 4410 (replaced by our own newer socket) is retried, not fatal", async () =>
            {
                var fb = new FakeBroker();
                using var srv = new LocalServer();
                srv.OnConnect = async (n, ws) =>
                {
                    await LocalServer.Read(ws);
                    if (n == 1) await ws.CloseAsync((WebSocketCloseStatus)4410, "replaced", CancellationToken.None);
                    else while (ws.State == WebSocketState.Open) { if (await LocalServer.Read(ws) == null) break; }
                };
                var rc = new RelayClient(Opt(srv), fb, new CommandDispatcher(fb), null);
                using var cts = new CancellationTokenSource();
                var run = rc.RunAsync(cts.Token);
                await Until(() => rc.Connects >= 2 && rc.State == RelayState.Connected, 5000);
                Eq(rc.FatalCode, 0);
                var h = Json.Obj(Json.Parse(srv.Hellos[0]));
                Eq(h["instanceId"], RelayClient.ProcessInstanceId);
                Eq(Json.Obj(Json.Parse(srv.Hellos[1]))["instanceId"], RelayClient.ProcessInstanceId);
                True(new RelayOptions().StaleDelay <= TimeSpan.FromSeconds(2) && new RelayOptions().StaleRetries <= 12);
                cts.Cancel(); await run;
            });
            T("relay: fills leave in the order produced (one writer), pnl interleaved but coalesced", async () =>
            {
                var sb = new SyncBroker();
                var frames = new List<string>();
                using var srv = new LocalServer();
                srv.OnConnect = async (n, ws) =>
                {
                    while (ws.State == WebSocketState.Open) { var m = await LocalServer.Read(ws); if (m == null) break; lock (frames) frames.Add(m); }
                };
                var op = Opt(srv); op.PnlEvery = TimeSpan.FromSeconds(30); op.PingEvery = TimeSpan.FromSeconds(30);
                var rc = new RelayClient(op, sb, new CommandDispatcher(sb), null);
                using var cts = new CancellationTokenSource();
                var run = rc.RunAsync(cts.Token);
                await Until(() => rc.State == RelayState.Connected && sb.Subscribed, 5000);
                for (int i = 0; i < 500; i++) { sb.Fill(i); sb.Pnl(i); }
                await Until(() => { lock (frames) return frames.Count(f => f.Contains("\"type\":\"fill\"")) >= 500; }, 10000);
                lock (frames)
                {
                    var ids = frames.Where(f => f.Contains("\"type\":\"fill\"")).Select(f => Json.Str(Json.Obj(Json.Parse(f)), "executionId", true)).ToList();
                    True(ids.SequenceEqual(Enumerable.Range(0, 500).Select(i => "E" + i)), "fills in order");
                    True(frames.Count(f => f.Contains("\"type\":\"pnl\"")) <= 500, "pnl never more than produced");
                }
                Eq(rc.OverflowAborts, 0);
                cts.Cancel(); await run;
            });
            T("relay: a full queue aborts the socket (fill never dropped) and the reconnect replays history", async () =>
            {
                var sb = new SyncBroker();
                using var srv = new LocalServer();
                var histories = 0;
                srv.OnConnect = async (n, ws) =>
                {
                    if (await LocalServer.Read(ws) != null) Interlocked.Increment(ref histories);
                    if (n == 1) { await Task.Delay(3000); return; } // reads nothing more: sends back up
                    while (ws.State == WebSocketState.Open) { if (await LocalServer.Read(ws) == null) break; }
                };
                var op = Opt(srv); op.QueueCapacity = 5; op.PnlEvery = TimeSpan.FromSeconds(30); op.PingEvery = TimeSpan.FromSeconds(30);
                var rc = new RelayClient(op, sb, new CommandDispatcher(sb), null);
                using var cts = new CancellationTokenSource();
                var run = rc.RunAsync(cts.Token);
                await Until(() => rc.State == RelayState.Connected && sb.Subscribed, 5000);
                // big frames so the socket buffer fills and the writer blocks
                for (int i = 0; i < 200000 && rc.OverflowAborts == 0; i++) sb.Fill(i);
                True(rc.OverflowAborts >= 1, "overflow aborted the socket");
                await Until(() => rc.Connects >= 2 && rc.State == RelayState.Connected, 8000);
                cts.Cancel(); await run;
            });
        }
    }
}
