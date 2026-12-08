// AnkhReflect add-on for NinjaTrader 8 (Paytience A3).
//
// Clean-room bridge written only from docs/ANKHREFLECT_SPEC.md + the public NinjaScript API.
// It connects OUT to Paytience (wss://<server>/api/ankh/ws), so no inbound port is opened on this PC.
// It never stores or transmits broker credentials — NinjaTrader is already logged into the Lucid Tradovate
// account; this add-on only places/reads orders on the accounts NinjaTrader has open.
//
// INSTALL + TEST: see ninjatrader/AnkhReflect/README.md. This file must be compiled inside the NinjaScript
// Editor on the user's PC (it cannot be compiled in the Paytience repo/CI — there is no NinjaTrader there).
// Spots that depend on exact NinjaTrader 8 API signatures are marked «VERIFY»; fix any the compiler flags.
//
// Protocol (JSON text frames), from the spec:
//   hello (add-on → app, first frame):  {"type":"hello","token":..,"version":..,"accounts":[names]}
//   cmd   (app → add-on):               {"type":"cmd","id":..,"op":..,"args":{..}}
//   reply (add-on → app):               {"type":"reply","id":..,"ok":true,"result":{..}}
//                                        {"type":"reply","id":..,"ok":false,"error":..,"unknown":bool}
//   pushes(add-on → app): history, fill, pnl, ping
//
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net.WebSockets;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using NinjaTrader.Cbi;
using NinjaTrader.Core;

namespace NinjaTrader.NinjaScript.AddOns
{
    public class AnkhReflectAddOn : AddOnBase
    {
        private const string AddOnVersion = "ankhreflect-1.0.0";

        private CancellationTokenSource _cts;
        private Task _worker;
        private ClientWebSocket _ws;
        private readonly SemaphoreSlim _sendLock = new SemaphoreSlim(1, 1);

        private string _serverUrl;   // e.g. wss://your-server/api/ankh/ws
        private string _token;       // pairing secret (>=32 chars), same as saved on the Connections page

        // Fills seen this process, deduped by executionId; and the per-account last pnl push time.
        private readonly HashSet<string> _seenExec = new HashSet<string>();
        private readonly object _execLock = new object();
        // Pending protective orders to submit once an entry fills: entry order name -> (account, bracket spec).
        private readonly ConcurrentDictionary<string, PendingBracket> _pending = new ConcurrentDictionary<string, PendingBracket>();
        // Our stable ids (clOrdId-based names) -> live NinjaTrader Order, so modify/cancel/snapshot can find them.
        private readonly ConcurrentDictionary<string, Order> _orders = new ConcurrentDictionary<string, Order>();

        private class PendingBracket
        {
            public string Account;
            public Instrument Instrument;
            public int Qty;
            public bool IsBuy;        // entry side
            public double StopPrice;
            public double TargetPrice;
            public string StopId;     // name for the stop order
            public string TpId;       // name for the target order
            public string Oco;        // shared OCO group
        }

        protected override void OnStateChange()
        {
            if (State == State.SetDefaults)
            {
                Name = "AnkhReflect";
                Description = "Paytience order bridge (connects out to the Paytience server).";
            }
            else if (State == State.Configure)
            {
                Start();
            }
            else if (State == State.Terminated)
            {
                Stop();
            }
        }

        // ---------------------------------------------------------------- lifecycle

        private void Start()
        {
            try
            {
                LoadConfig();
            }
            catch (Exception ex)
            {
                Log("AnkhReflect config error: " + ex.Message, Cbi.LogLevel.Error);
                return; // no config -> do nothing; fix config.json and restart NinjaTrader
            }
            _cts = new CancellationTokenSource();
            _worker = Task.Run(() => ConnectLoop(_cts.Token));
            Log("AnkhReflect starting -> " + _serverUrl, Cbi.LogLevel.Information);
        }

        private void Stop()
        {
            try { _cts?.Cancel(); } catch { }
            try { _ws?.Abort(); } catch { }
            // Detach execution handlers so we don't leak after reload.
            lock (Account.All)
                foreach (var a in Account.All)
                    a.ExecutionUpdate -= OnExecutionUpdate;
        }

        private void LoadConfig()
        {
            // config.json lives next to NinjaTrader's user data, so it is never inside the repo/build:
            //   %USERPROFILE%\Documents\NinjaTrader 8\AnkhReflect\config.json
            var dir = Path.Combine(Core.Globals.UserDataDir, "AnkhReflect");
            var path = Path.Combine(dir, "config.json");
            if (!File.Exists(path))
            {
                Directory.CreateDirectory(dir);
                File.WriteAllText(path, "{\n  \"serverUrl\": \"wss://YOUR-SERVER/api/ankh/ws\",\n  \"token\": \"PUT-YOUR-32+CHAR-PAIRING-SECRET-HERE\"\n}\n");
                throw new Exception("wrote a template config.json at " + path + " — fill it in and restart NinjaTrader");
            }
            var cfg = JObject.Parse(File.ReadAllText(path));
            _serverUrl = (string)cfg["serverUrl"];
            _token = (string)cfg["token"];
            if (string.IsNullOrWhiteSpace(_serverUrl) || string.IsNullOrWhiteSpace(_token) || _token.Length < 32)
                throw new Exception("serverUrl missing or token shorter than 32 chars in " + path);
        }

        // ---------------------------------------------------------------- connect / reconnect

        private async Task ConnectLoop(CancellationToken ct)
        {
            var backoff = 2000;
            while (!ct.IsCancellationRequested)
            {
                try
                {
                    _ws = new ClientWebSocket();
                    await _ws.ConnectAsync(new Uri(_serverUrl), ct);
                    backoff = 2000;
                    Log("AnkhReflect connected", Cbi.LogLevel.Information);

                    await SendHello(ct);
                    await SendHistory(ct);          // fills so far this session (history, not new events)
                    AttachExecutionHandlers();
                    var pnlTimer = StartPnlPump(ct); // pushes pnl at least every 3s (spec: <=5s)

                    await ReceiveLoop(ct);           // blocks until the socket closes
                    pnlTimer.Dispose();
                }
                catch (OperationCanceledException) { break; }
                catch (Exception ex)
                {
                    Log("AnkhReflect disconnected: " + ex.Message, Cbi.LogLevel.Warning);
                }
                // Never silent: the Paytience side already treats a dropped socket as broker-not-connected
                // and fails mutations closed. We just keep trying to reconnect.
                try { _ws?.Dispose(); } catch { }
                if (ct.IsCancellationRequested) break;
                await Task.Delay(backoff, ct).ContinueWith(_ => { });
                backoff = Math.Min(backoff * 2, 30000);
            }
        }

        private async Task SendHello(CancellationToken ct)
        {
            var names = AccountNames();
            var hello = new JObject
            {
                ["type"] = "hello",
                ["token"] = _token,
                ["version"] = AddOnVersion,
                ["accounts"] = new JArray(names)
            };
            await SendRaw(hello, ct);
        }

        private Timer StartPnlPump(CancellationToken ct)
        {
            return new Timer(_ =>
            {
                try
                {
                    if (_ws?.State != WebSocketState.Open) return;
                    foreach (var a in SnapshotAccounts())
                    {
                        var pnl = new JObject
                        {
                            ["type"] = "pnl",
                            ["account"] = (string)a["name"],
                            ["netLiq"] = a["netLiq"],
                            ["openPnl"] = a["openPnl"],
                            ["timestamp"] = DateTime.UtcNow.ToString("o")
                        };
                        // Fire-and-forget; the send lock serialises with command replies.
                        _ = SendRaw(pnl, ct);
                    }
                }
                catch { /* best-effort heartbeat */ }
            }, null, 1000, 3000);
        }

        // ---------------------------------------------------------------- receive / dispatch

        private async Task ReceiveLoop(CancellationToken ct)
        {
            var buf = new byte[64 * 1024];
            var sb = new StringBuilder();
            while (!ct.IsCancellationRequested && _ws.State == WebSocketState.Open)
            {
                WebSocketReceiveResult r;
                sb.Clear();
                do
                {
                    r = await _ws.ReceiveAsync(new ArraySegment<byte>(buf), ct);
                    if (r.MessageType == WebSocketMessageType.Close)
                    {
                        await _ws.CloseAsync(WebSocketCloseStatus.NormalClosure, "bye", CancellationToken.None);
                        return;
                    }
                    sb.Append(Encoding.UTF8.GetString(buf, 0, r.Count));
                } while (!r.EndOfMessage);

                JObject msg;
                try { msg = JObject.Parse(sb.ToString()); }
                catch { continue; }

                if ((string)msg["type"] == "cmd")
                    await HandleCommand(msg, ct);
                // The add-on initiates ping; the app does not command us otherwise.
            }
        }

        private async Task HandleCommand(JObject msg, CancellationToken ct)
        {
            var id = (string)msg["id"];
            var op = (string)msg["op"];
            var args = (JObject)msg["args"] ?? new JObject();
            try
            {
                JObject result;
                switch (op)
                {
                    case "snapshot": result = new JObject { ["accounts"] = new JArray(SnapshotAccounts()) }; break;
                    case "status":   result = new JObject { ["connected"] = true, ["accounts"] = new JArray(AccountNames()) }; break;
                    case "place_bracket": result = PlaceBracket(args); break;
                    case "modify_stop":   result = ModifyStop(args); break;
                    case "cancel_all":    CancelAll((string)args["account"]); result = new JObject(); break;
                    case "cancel_order":  result = CancelOrder(args); break;
                    case "flatten":       Flatten((string)args["account"]); result = new JObject(); break;
                    default: await Reply(id, false, null, "unknown op: " + op, false, ct); return;
                }
                await Reply(id, true, result, null, false, ct);
            }
            catch (UnknownOutcomeException ex)
            {
                // We could not tell whether the broker acted -> unknown:true so Paytience pauses + reconciles.
                await Reply(id, false, null, ex.Message, true, ct);
            }
            catch (Exception ex)
            {
                await Reply(id, false, null, ex.Message, false, ct);
            }
        }

        private Task Reply(string id, bool ok, JObject result, string error, bool unknown, CancellationToken ct)
        {
            var o = new JObject { ["type"] = "reply", ["id"] = id, ["ok"] = ok };
            if (ok) o["result"] = result ?? new JObject();
            else { o["error"] = error ?? "error"; if (unknown) o["unknown"] = true; }
            return SendRaw(o, ct);
        }

        private async Task SendRaw(JObject o, CancellationToken ct)
        {
            var bytes = Encoding.UTF8.GetBytes(o.ToString(Formatting.None));
            await _sendLock.WaitAsync(ct);
            try
            {
                if (_ws?.State == WebSocketState.Open)
                    await _ws.SendAsync(new ArraySegment<byte>(bytes), WebSocketMessageType.Text, true, ct);
            }
            finally { _sendLock.Release(); }
        }

        // ---------------------------------------------------------------- account reads / snapshot

        private List<string> AccountNames()
        {
            var names = new List<string>();
            lock (Account.All)
                foreach (var a in Account.All)
                    names.Add(a.Name);
            return names;
        }

        private Account FindAccount(string name)
        {
            lock (Account.All)
                foreach (var a in Account.All)
                    if (string.Equals(a.Name, name, StringComparison.OrdinalIgnoreCase))
                        return a;
            throw new Exception("account not open in NinjaTrader: " + name);
        }

        // Builds the {"name","netLiq","openPnl","positions":[..],"workingOrders":[..]} object per account.
        private List<JObject> SnapshotAccounts()
        {
            var outList = new List<JObject>();
            lock (Account.All)
            {
                foreach (var a in Account.All)
                {
                    var o = new JObject { ["name"] = a.Name };
                    try
                    {
                        // «VERIFY» AccountItem enum + Currency: NetLiquidation and UnrealizedProfitLoss.
                        double netLiq = a.Get(AccountItem.NetLiquidation, Currency.UsDollar);
                        double openPnl = a.Get(AccountItem.UnrealizedProfitLoss, Currency.UsDollar);
                        o["netLiq"] = netLiq;
                        o["openPnl"] = openPnl;

                        var positions = new JArray();
                        foreach (var p in a.Positions)
                        {
                            if (p.MarketPosition == MarketPosition.Flat) continue;
                            int net = p.MarketPosition == MarketPosition.Long ? p.Quantity : -p.Quantity;
                            positions.Add(new JObject
                            {
                                ["symbol"] = p.Instrument.FullName,
                                ["contract"] = p.Instrument.FullName,
                                ["netPos"] = net,
                                ["netPrice"] = p.AveragePrice
                            });
                        }
                        o["positions"] = positions;

                        var working = new JArray();
                        foreach (var ord in a.Orders)
                        {
                            if (!IsWorking(ord)) continue;
                            working.Add(new JObject
                            {
                                ["orderId"] = StableId(ord),              // our clOrdId-based name (modify_stop targets this)
                                ["symbol"] = ord.Instrument.FullName,
                                ["contract"] = ord.Instrument.FullName,
                                ["action"] = IsBuy(ord.OrderAction) ? "buy" : "sell",
                                ["qty"] = ord.Quantity,
                                ["orderType"] = OrderTypeWire(ord.OrderType),
                                ["price"] = ord.LimitPrice,
                                ["stopPrice"] = ord.StopPrice
                            });
                        }
                        o["workingOrders"] = working;
                    }
                    catch (Exception ex)
                    {
                        o["error"] = ex.Message;   // Paytience turns this into a BrokerError for that account
                    }
                    outList.Add(o);
                }
            }
            return outList;
        }

        private static bool IsWorking(Order ord)
        {
            // «VERIFY» OrderState names across NT8 versions.
            return ord.OrderState == OrderState.Working
                || ord.OrderState == OrderState.Accepted
                || ord.OrderState == OrderState.Submitted
                || ord.OrderState == OrderState.TriggerPending;
        }

        private static bool IsBuy(OrderAction a) => a == OrderAction.Buy || a == OrderAction.BuyToCover;

        private static string OrderTypeWire(OrderType t)
        {
            switch (t)
            {
                case OrderType.Limit: return "limit";
                case OrderType.StopMarket: return "stop";
                case OrderType.StopLimit: return "stop";
                case OrderType.Market: return "market";
                default: return "limit";
            }
        }

        // The id Paytience knows an order by: the Name we set at submit (clOrdId / clOrdId-SL / clOrdId-TP),
        // falling back to the broker order id if we didn't name it.
        private string StableId(Order ord)
        {
            foreach (var kv in _orders)
                if (ReferenceEquals(kv.Value, ord)) return kv.Key;
            return !string.IsNullOrEmpty(ord.Name) ? ord.Name : ord.OrderId;
        }

        // ---------------------------------------------------------------- writes

        private JObject PlaceBracket(JObject args)
        {
            var acctName = (string)args["account"];
            var acct = FindAccount(acctName);
            var contract = (string)args["contract"];
            var instrument = ResolveInstrument(contract);
            bool isBuy = string.Equals((string)args["action"], "buy", StringComparison.OrdinalIgnoreCase);
            int qty = (int)args["qty"];
            string entryType = ((string)args["orderType"] ?? "market").ToLowerInvariant();
            double stopLoss = double.Parse((string)args["stopLoss"]);
            double takeProfit = double.Parse((string)args["takeProfit"]);
            string clOrdId = (string)args["clOrdId"];

            string entryId = clOrdId;
            string stopId = clOrdId + "-SL";
            string tpId = clOrdId + "-TP";
            string oco = clOrdId + "-OCO";

            var entryAction = isBuy ? OrderAction.Buy : OrderAction.Sell;   // «VERIFY» SellShort for opening shorts on this account type
            Order entry;
            if (entryType == "limit")
            {
                double limitPrice = double.Parse((string)args["limitPrice"]);
                entry = acct.CreateOrder(instrument, entryAction, OrderType.Limit, OrderEntry.Automated,
                    TimeInForce.Day, qty, limitPrice, 0, string.Empty, entryId, Core.Globals.MaxDate, null);
            }
            else
            {
                entry = acct.CreateOrder(instrument, entryAction, OrderType.Market, OrderEntry.Automated,
                    TimeInForce.Day, qty, 0, 0, string.Empty, entryId, Core.Globals.MaxDate, null);
            }

            // Remember the protective legs to submit once the entry fills; return the three ids now (spec contract).
            _pending[entryId] = new PendingBracket
            {
                Account = acctName,
                Instrument = instrument,
                Qty = qty,
                IsBuy = isBuy,
                StopPrice = stopLoss,
                TargetPrice = takeProfit,
                StopId = stopId,
                TpId = tpId,
                Oco = oco
            };
            _orders[entryId] = entry;

            try
            {
                acct.Submit(new[] { entry });
            }
            catch (Exception ex)
            {
                _pending.TryRemove(entryId, out _);
                _orders.TryRemove(entryId, out _);
                // Submit threw synchronously -> nothing was sent -> a plain failure (not unknown).
                throw new Exception("entry submit failed: " + ex.Message);
            }
            return new JObject { ["orderId"] = entryId, ["stopId"] = stopId, ["tpId"] = tpId };
        }

        // Submit the OCO stop + target once the entry has filled.
        private void SubmitProtective(PendingBracket b, Account acct)
        {
            var stopAction = b.IsBuy ? OrderAction.Sell : OrderAction.Buy;   // opposite of entry
            var stop = acct.CreateOrder(b.Instrument, stopAction, OrderType.StopMarket, OrderEntry.Automated,
                TimeInForce.Gtc, b.Qty, 0, b.StopPrice, b.Oco, b.StopId, Core.Globals.MaxDate, null);
            var target = acct.CreateOrder(b.Instrument, stopAction, OrderType.Limit, OrderEntry.Automated,
                TimeInForce.Gtc, b.Qty, b.TargetPrice, 0, b.Oco, b.TpId, Core.Globals.MaxDate, null);
            _orders[b.StopId] = stop;
            _orders[b.TpId] = target;
            acct.Submit(new[] { stop, target });
        }

        private JObject ModifyStop(JObject args)
        {
            var acct = FindAccount((string)args["account"]);
            var orderId = (string)args["orderId"];
            double stopPrice = double.Parse((string)args["stopPrice"]);
            if (!_orders.TryGetValue(orderId, out var ord) || !IsWorking(ord))
                throw new UnknownOutcomeException("stop order not found/working: " + orderId); // Paytience reconciles via snapshot
            ord.StopPriceChanged = stopPrice; // «VERIFY» property name: set new stop then Change()
            acct.Change(new[] { ord });
            return new JObject(); // ack only; Paytience confirms with a snapshot
        }

        private JObject CancelOrder(JObject args)
        {
            var acct = FindAccount((string)args["account"]);
            var orderId = (string)args["orderId"];
            // Refuse to cancel a protective order (spec): only an unfilled ENTRY may be cancelled here.
            if (orderId.EndsWith("-SL") || orderId.EndsWith("-TP"))
                throw new Exception("refusing to cancel a protective order: " + orderId);
            if (!_orders.TryGetValue(orderId, out var ord))
                throw new Exception("order not found: " + orderId);
            acct.Cancel(new[] { ord });
            return new JObject();
        }

        private void CancelAll(string acctName)
        {
            var acct = FindAccount(acctName);
            var working = acct.Orders.Where(IsWorking).ToList();
            if (working.Count > 0) acct.Cancel(working);
        }

        private void Flatten(string acctName)
        {
            var acct = FindAccount(acctName);
            // Cancel working orders first, then flatten any open positions.
            var working = acct.Orders.Where(IsWorking).ToList();
            if (working.Count > 0) acct.Cancel(working);
            var instruments = acct.Positions
                .Where(p => p.MarketPosition != MarketPosition.Flat)
                .Select(p => p.Instrument).Distinct().ToList();
            if (instruments.Count > 0) acct.Flatten(instruments); // «VERIFY» Flatten(IEnumerable<Instrument>)
        }

        private Instrument ResolveInstrument(string contract)
        {
            // «VERIFY» contract naming: Paytience sends the Tradovate contract string (e.g. "MNQ 03-26" or "MNQ").
            // Instrument.GetInstrument may need the full "MNQ 03-26" form. Adjust the mapping on your PC if needed.
            var inst = Instrument.GetInstrument(contract);
            if (inst == null) throw new Exception("instrument not found: " + contract);
            return inst;
        }

        // ---------------------------------------------------------------- fills / history

        private void AttachExecutionHandlers()
        {
            lock (Account.All)
                foreach (var a in Account.All)
                {
                    a.ExecutionUpdate -= OnExecutionUpdate;
                    a.ExecutionUpdate += OnExecutionUpdate;
                }
        }

        private async Task SendHistory(CancellationToken ct)
        {
            var fills = new JArray();
            lock (Account.All)
                foreach (var a in Account.All)
                    foreach (var e in a.Executions)
                    {
                        var jf = ExecToJson(a.Name, e);
                        if (jf != null) { fills.Add(jf); lock (_execLock) _seenExec.Add((string)jf["executionId"]); }
                    }
            await SendRaw(new JObject { ["type"] = "history", ["fills"] = fills }, ct);
        }

        private void OnExecutionUpdate(object sender, ExecutionEventArgs e)
        {
            try
            {
                var acctName = e.Execution?.Account?.Name;
                var jf = ExecToJson(acctName, e.Execution);
                if (jf == null) return;
                var execId = (string)jf["executionId"];
                lock (_execLock) { if (!_seenExec.Add(execId)) return; } // dedup

                // If this execution fills an entry we are tracking, submit its protective OCO legs now.
                var orderName = e.Execution?.Order?.Name;
                if (!string.IsNullOrEmpty(orderName) && _pending.TryRemove(orderName, out var pend))
                {
                    try { SubmitProtective(pend, e.Execution.Account); }
                    catch (Exception ex) { Log("AnkhReflect protective submit failed: " + ex.Message, Cbi.LogLevel.Error); }
                }

                jf["type"] = "fill";
                _ = SendRaw(jf, _cts.Token);
            }
            catch { /* never throw out of an NT event handler */ }
        }

        private JObject ExecToJson(string acctName, Execution e)
        {
            if (e == null || e.Order == null) return null;
            // «VERIFY» Execution property names: ExecutionId, Price, Quantity, Time; action from the order.
            return new JObject
            {
                ["type"] = "fill",
                ["account"] = acctName,
                ["executionId"] = e.ExecutionId,
                ["orderId"] = !string.IsNullOrEmpty(e.Order.Name) ? e.Order.Name : e.Order.OrderId,
                ["symbol"] = e.Instrument != null ? e.Instrument.FullName : e.Order.Instrument.FullName,
                ["action"] = IsBuy(e.Order.OrderAction) ? "Buy" : "Sell",
                ["qty"] = e.Quantity,
                ["price"] = e.Price,
                ["timestamp"] = e.Time.ToUniversalTime().ToString("o")
            };
        }

        private void Log(string msg, Cbi.LogLevel level)
        {
            try { NinjaTrader.Code.Output.Process(msg, PrintTo.OutputTab1); } catch { }
        }

        private class UnknownOutcomeException : Exception
        {
            public UnknownOutcomeException(string m) : base(m) { }
        }
    }
}
