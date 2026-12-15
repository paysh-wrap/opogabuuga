using System;
using System.Collections.Generic;
using System.Linq;
using System.Net;
using System.Net.WebSockets;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using AnkhReflect.Core;

namespace AnkhReflect.Tests
{
    static partial class Program
    {
        static int _pass, _fail;
        static readonly List<(string, Func<Task>)> Tests = new List<(string, Func<Task>)>();

        static void T(string name, Action a) { Tests.Add((name, () => { a(); return Task.CompletedTask; })); }
        static void T(string name, Func<Task> a) { Tests.Add((name, a)); }
        static void True(bool c, string what = "") { if (!c) throw new Exception("assert failed " + what); }
        static void Eq(object a, object b, string what = "") { if (!Equals(a, b)) throw new Exception($"expected [{b}] got [{a}] {what}"); }
        static void Throws<E>(Action a) where E : Exception
        {
            try { a(); } catch (E) { return; }
            throw new Exception("expected " + typeof(E).Name);
        }

        static async Task<Dictionary<string, object>> Send(CommandDispatcher d, string op, string argsJson, string id = "c1")
        {
            string reply = await d.HandleAsync("{\"type\":\"cmd\",\"id\":\"" + id + "\",\"op\":\"" + op + "\",\"args\":" + argsJson + "}");
            True(reply != null, "reply expected");
            return Json.Obj(Json.Parse(reply));
        }

        const string Bracket = "{\"account\":\"LTP100K1\",\"contract\":\"MNQZ6\",\"action\":\"buy\",\"qty\":2,\"orderType\":\"market\",\"stopLoss\":\"19900.25\",\"takeProfit\":\"20150\",\"clOrdId\":\"abc123\"}";

        static async Task<int> Main(string[] args)
        {
            RegisterJson(); RegisterContract(); RegisterDispatcher(); RegisterRelay(); RegisterRelay2(); RegisterQueue(); RegisterSafety(); RegisterSelfTest(); RegisterSettings(); RegisterAutoSelfTest();
            foreach (var (name, fn) in Tests)
            {
                try { await fn(); _pass++; Console.WriteLine("  ok    " + name); }
                catch (Exception e) { _fail++; Console.WriteLine("  FAIL  " + name + " -> " + e.Message); }
            }
            Console.WriteLine($"\n{_pass} passed, {_fail} failed");
            return _fail == 0 ? 0 : 1;
        }

        // ---------------------------------------------------------------- JSON
        static void RegisterJson()
        {
            T("json: parse object/array/number/literals", () =>
            {
                var o = Json.Obj(Json.Parse(" {\"a\":1,\"b\":[true,false,null,2.50],\"c\":{\"d\":\"x\"}} "));
                Eq(o["a"], 1L);
                var b = (List<object>)o["b"];
                Eq(b[0], true); Eq(b[1], false); Eq(b[2], null); Eq(b[3], 2.50m);
                Eq(Json.Str(Json.Obj(o["c"]), "d", true), "x");
            });
            T("json: string escapes and unicode round-trip", () =>
            {
                string s = "q\"uote\\ \n\t\u00e9 \u20ac \u0001";
                string w = Json.Write(new Dictionary<string, object> { { "k", s } });
                Eq(Json.Str(Json.Obj(Json.Parse(w)), "k", true), s);
                Eq(Json.Str(Json.Obj(Json.Parse("{\"k\":\"\\u00e9\\/\"}")), "k", true), "\u00e9/");
            });
            T("json: decimals are written as strings, ints as numbers, exact", () =>
            {
                string w = Json.Write(new Dictionary<string, object> { { "p", 19900.25m }, { "q", 2 }, { "n", null }, { "t", true } });
                Eq(w, "{\"p\":\"19900.25\",\"q\":2,\"n\":null,\"t\":true}");
                Eq(Json.Write(0.1m + 0.2m), "\"0.3\"");
            });
            T("json: DateTime is ISO-8601 UTC", () =>
                Eq(Json.Write(new DateTime(2026, 12, 4, 15, 30, 1, 5, DateTimeKind.Utc)), "\"2026-12-04T15:30:01.005Z\""));
            T("json: doubles are refused (no float rounding of prices)", () => Throws<JsonException>(() => Json.Write(1.5)));
            T("json: garbage is rejected", () =>
            {
                foreach (string bad in new[] { "", "{", "{\"a\"}", "{\"a\":1,}x", "[1,2", "\"abc", "{\"a\":tru}", "{} {}", "{\"a\":\"\\q\"}", "nul" })
                    Throws<JsonException>(() => Json.Parse(bad));
                Throws<JsonException>(() => Json.Parse(new string('[', 100) + new string(']', 100)));
            });
            T("json: typed getters accept string or number decimals, reject fractions for ints", () =>
            {
                var o = Json.Obj(Json.Parse("{\"s\":\"1.5\",\"n\":2,\"f\":2.5}"));
                Eq(Json.Dec(o, "s", true), 1.5m); Eq(Json.Int(o, "n", true), 2);
                Throws<JsonException>(() => Json.Int(o, "f", true));
                Throws<JsonException>(() => Json.Dec(o, "missing", true));
                Eq(Json.Dec(o, "missing", false), null);
            });
        }

        // ---------------------------------------------------------------- contract mapping
        static void RegisterContract()
        {
            T("contract: MNQZ6 -> MNQ 12-26", () => Eq(ContractMap.ToNinjaTrader("MNQZ6", 2026), "MNQ 12-26"));
            T("contract: all twelve month codes", () =>
            {
                string codes = "FGHJKMNQUVXZ";
                for (int i = 0; i < 12; i++)
                    Eq(ContractMap.ToNinjaTrader("MGC" + codes[i] + "7", 2026), $"MGC {i + 1:00}-27", codes[i].ToString());
            });
            T("contract: two-digit year, lowercase, spaces", () =>
            {
                Eq(ContractMap.ToNinjaTrader("MNQZ26", 2026), "MNQ 12-26");
                Eq(ContractMap.ToNinjaTrader(" mnqh7 ", 2026), "MNQ 03-27");
            });
            T("contract: one-digit year picks the right decade", () =>
            {
                Eq(ContractMap.ToNinjaTrader("MNQZ0", 2029), "MNQ 12-30");
                Eq(ContractMap.ToNinjaTrader("MNQZ5", 2026), "MNQ 12-25"); // last year still allowed
                Eq(ContractMap.ToNinjaTrader("MNQZ4", 2026), "MNQ 12-34"); // two years back means next decade
            });
            T("contract: already NinjaTrader name passes through", () => Eq(ContractMap.ToNinjaTrader("MNQ 12-26", 2026), "MNQ 12-26"));
            T("contract: refuses continuous / junk symbols", () =>
            {
                foreach (string bad in new[] { "MNQ1!", "MNQ", "", "  ", "MNQZ", "MNQ Z6", "MNQ 13-26", "$$$" })
                    Throws<ArgumentException>(() => ContractMap.ToNinjaTrader(bad, 2026));
            });
            T("contract: reverse mapping and root", () =>
            {
                Eq(ContractMap.FromNinjaTrader("MNQ 12-26"), "MNQZ6");
                Eq(ContractMap.FromNinjaTrader("MGC 02-27"), "MGCG7");
                Eq(ContractMap.FromNinjaTrader("weird"), "weird");
                Eq(ContractMap.Root("MNQ 12-26"), "MNQ"); Eq(ContractMap.Root("MGCZ6"), "MGC"); Eq(ContractMap.Root("ES 03-27"), "ES");
            });
        }

        // ---------------------------------------------------------------- dispatcher
        static void RegisterDispatcher()
        {
            T("dispatch: snapshot shape (decimal strings, ints, contract in Paytience form)", async () =>
            {
                var fb = new FakeBroker("LTP100K1");
                var d = new CommandDispatcher(fb);
                await Send(d, "place_bracket", Bracket);
                var r = await Send(d, "snapshot", "{}");
                Eq(r["ok"], true);
                var a = Json.Obj(((List<object>)Json.Obj(r["result"])["accounts"])[0]);
                Eq(a["name"], "LTP100K1"); Eq(a["netLiq"], "25000"); Eq(a["openPnl"], "0");
                var p = Json.Obj(((List<object>)a["positions"])[0]);
                Eq(p["netPos"], 2L); Eq(p["netPrice"], "20000"); Eq(p["symbol"], "MNQ"); Eq(p["contract"], "MNQZ6");
                var orders = ((List<object>)a["workingOrders"]).Select(Json.Obj).ToList();
                Eq(orders.Count, 2);
                var stop = orders.First(o => (string)o["orderType"] == "Stop");
                Eq(stop["stopPrice"], "19900.25"); Eq(stop["action"], "Sell"); Eq(stop["qty"], 2L);
                Eq(orders.First(o => (string)o["orderType"] == "Limit")["price"], "20150");
            });
            T("dispatch: place_bracket converts contract and returns three ids", async () =>
            {
                var fb = new FakeBroker();
                var d = new CommandDispatcher(fb, null, () => 2026);
                var r = await Send(d, "place_bracket", Bracket);
                Eq(r["ok"], true);
                var res = Json.Obj(r["result"]);
                Eq(res["orderId"], "AR-abc123-E"); Eq(res["stopId"], "AR-abc123-S"); Eq(res["tpId"], "AR-abc123-T");
                Eq(fb.LastBracket.Contract, "MNQ 12-26"); Eq(fb.LastBracket.StopLoss, 19900.25m); Eq(fb.LastBracket.Qty, 2);
                Eq(fb.NetPos("LTP100K1"), 2);
            });
            T("dispatch: limit entry needs a limit price between stop and target", async () =>
            {
                var d = new CommandDispatcher(new FakeBroker());
                string lim(string px) => Bracket.Replace("\"market\"", "\"limit\"" + (px == null ? "" : ",\"limitPrice\":\"" + px + "\""));
                Eq((await Send(d, "place_bracket", lim(null)))["ok"], false);
                Eq((await Send(d, "place_bracket", lim("19800")))["ok"], false);
                Eq((await Send(d, "place_bracket", lim("20200")))["ok"], false);
                Eq((await Send(d, "place_bracket", lim("20000")))["ok"], true);
            });
            T("dispatch: unknown op is rejected and never reaches the broker", async () =>
            {
                var fb = new FakeBroker();
                var d = new CommandDispatcher(fb);
                foreach (string op in new[] { "rm_rf", "SNAPSHOT", "place_order", "", "close_all" })
                {
                    var r = await Send(d, op, "{}");
                    Eq(r["ok"], false, op); Eq(r["unknown"], false, op);
                    True(((string)r["error"]).Length > 0);
                }
                Eq(fb.PlaceCalls + fb.FlattenCalls + fb.CancelAllCalls + fb.ModifyCalls, 0);
            });
            T("dispatch: bad arguments are refused before the broker (known not done)", async () =>
            {
                var fb = new FakeBroker();
                var d = new CommandDispatcher(fb);
                var bad = new[]
                {
                    Bracket.Replace("\"buy\"", "\"hold\""),
                    Bracket.Replace("\"qty\":2", "\"qty\":0"),
                    Bracket.Replace("\"qty\":2", "\"qty\":99999"),
                    Bracket.Replace("\"qty\":2", "\"qty\":101"),   // above the largest Lucid cap (150K = 100 micros)
                    Bracket.Replace("\"qty\":2", "\"qty\":1.5"),
                    Bracket.Replace("\"MNQZ6\"", "\"MNQ1!\""),
                    Bracket.Replace("\"19900.25\"", "\"20300\""),       // buy with stop above target
                    Bracket.Replace("\"market\"", "\"stop\""),
                    Bracket.Replace(",\"clOrdId\":\"abc123\"", ""),
                    Bracket.Replace("\"stopLoss\":\"19900.25\"", "\"stopLoss\":\"abc\""),
                    Bracket.Replace("\"stopLoss\":\"19900.25\"", "\"stopLoss\":\"-1\""),
                    Bracket.Replace("\"account\":\"LTP100K1\"", "\"account\":\"\""),
                };
                foreach (string b in bad)
                {
                    var r = await Send(d, "place_bracket", b);
                    Eq(r["ok"], false, b); Eq(r["unknown"], false, b);
                }
                Eq((await Send(d, "modify_stop", "{\"account\":\"LTP100K1\",\"orderId\":\"x\"}"))["ok"], false);
                Eq((await Send(d, "flatten", "{}"))["ok"], false);
                Eq(fb.PlaceCalls + fb.ModifyCalls + fb.FlattenCalls, 0);
            });
            T("dispatch: sell bracket geometry is checked the other way round", async () =>
            {
                var d = new CommandDispatcher(new FakeBroker());
                string sell = Bracket.Replace("\"buy\"", "\"sell\"");
                Eq((await Send(d, "place_bracket", sell))["ok"], false); // stop below target is wrong for a sell
                string ok = sell.Replace("19900.25", "20150").Replace("\"takeProfit\":\"20150\"", "\"takeProfit\":\"19900\"");
                Eq((await Send(d, "place_bracket", ok))["ok"], true);
            });
            T("dispatch: known broker refusal -> ok:false unknown:false, and no retry", async () =>
            {
                var fb = new FakeBroker { FailNext = "order rejected: market closed" };
                var d = new CommandDispatcher(fb);
                var r = await Send(d, "place_bracket", Bracket);
                Eq(r["ok"], false); Eq(r["unknown"], false); True(((string)r["error"]).Contains("market closed"));
                Eq(fb.PlaceCalls, 1, "must not be retried");
                await Task.Delay(50);
                Eq(fb.PlaceCalls, 1, "still no retry");
            });
            T("dispatch: exception after submit -> unknown:true, never retried", async () =>
            {
                var fb = new FakeBroker { ThrowAfterSubmitNext = true };
                var d = new CommandDispatcher(fb);
                var r = await Send(d, "place_bracket", Bracket);
                Eq(r["ok"], false); Eq(r["unknown"], true);
                Eq(fb.PlaceCalls, 1);
                Eq(fb.NetPos("LTP100K1"), 2, "the order really did go through: this is exactly why unknown matters");
            });
            T("dispatch: every mutation maps unexpected exceptions to unknown:true", async () =>
            {
                foreach (var (op, args) in new[] { ("flatten", "{\"account\":\"LTP100K1\"}"), ("modify_stop", "{\"account\":\"LTP100K1\",\"orderId\":\"AR-abc123-S\",\"stopPrice\":\"19950\"}") })
                {
                    var fb = new FakeBroker();
                    var d = new CommandDispatcher(fb);
                    await Send(d, "place_bracket", Bracket);
                    fb.ThrowAfterSubmitNext = true;
                    var r = await Send(d, op, args);
                    Eq(r["ok"], false, op); Eq(r["unknown"], true, op);
                }
            });
            T("dispatch: BrokerException(unknown:true) is passed through", async () =>
            {
                var d = new CommandDispatcher(new ThrowingBroker(new BrokerException("submit state lost", true)));
                var r = await Send(d, "flatten", "{\"account\":\"A\"}");
                Eq(r["ok"], false); Eq(r["unknown"], true);
            });
            T("dispatch: a read that fails is unknown:false", async () =>
            {
                var d = new CommandDispatcher(new ThrowingBroker(new InvalidOperationException("boom")));
                var r = await Send(d, "snapshot", "{}");
                Eq(r["ok"], false); Eq(r["unknown"], false);
            });
            T("dispatch: a mutation that hangs times out as unknown:true", async () =>
            {
                var fb = new FakeBroker { HangNextMutation = true };
                var d = new CommandDispatcher(fb, TimeSpan.FromMilliseconds(200));
                var r = await Send(d, "flatten", "{\"account\":\"LTP100K1\"}");
                Eq(r["ok"], false); Eq(r["unknown"], true);
            });
            T("dispatch: a second mutation while one is stuck is refused as not sent", async () =>
            {
                var fb = new FakeBroker { HangNextMutation = true };
                var d = new CommandDispatcher(fb, TimeSpan.FromMilliseconds(600));
                var first = Send(d, "flatten", "{\"account\":\"LTP100K1\"}", "c1");
                await Task.Delay(50);
                var second = await Send(d, "cancel_all", "{\"account\":\"LTP100K1\"}", "c2");
                Eq(second["ok"], false); Eq(second["unknown"], false); Eq(fb.CancelAllCalls, 0);
                Eq((await first)["unknown"], true);
            });
            T("dispatch: modify_stop acks, and moves only the stop", async () =>
            {
                var fb = new FakeBroker();
                var d = new CommandDispatcher(fb);
                await Send(d, "place_bracket", Bracket);
                var r = await Send(d, "modify_stop", "{\"account\":\"LTP100K1\",\"orderId\":\"AR-abc123-S\",\"stopPrice\":\"19950.5\"}");
                Eq(r["ok"], true);
                Eq(fb.Orders("LTP100K1").First(o => o.OrderType == "Stop").StopPrice, 19950.5m);
                var miss = await Send(d, "modify_stop", "{\"account\":\"LTP100K1\",\"orderId\":\"nope\",\"stopPrice\":\"19950\"}");
                Eq(miss["ok"], false); Eq(miss["unknown"], false);
            });
            T("dispatch: cancel_order refuses protective orders, allows an unfilled entry", async () =>
            {
                var fb = new FakeBroker();
                var d = new CommandDispatcher(fb);
                string lim = Bracket.Replace("\"market\"", "\"limit\",\"limitPrice\":\"19990\"");
                await Send(d, "place_bracket", lim);                                   // limit entry works (stays working)
                Eq(fb.Orders("LTP100K1").Count, 1);
                var stopOnly = new FakeBroker();
                var d2 = new CommandDispatcher(stopOnly);
                await Send(d2, "place_bracket", Bracket);
                foreach (string id in new[] { "AR-abc123-S", "AR-abc123-T" })
                {
                    var r = await Send(d2, "cancel_order", "{\"account\":\"LTP100K1\",\"orderId\":\"" + id + "\"}");
                    Eq(r["ok"], false, id); Eq(r["unknown"], false, id); True(((string)r["error"]).Contains("protective"));
                }
                Eq(stopOnly.Orders("LTP100K1").Count, 2);
                var ok = await Send(d, "cancel_order", "{\"account\":\"LTP100K1\",\"orderId\":\"AR-abc123-E\"}");
                Eq(ok["ok"], true); Eq(fb.Orders("LTP100K1").Count, 0);
            });
            T("dispatch: cancel_all, flatten, status", async () =>
            {
                var fb = new FakeBroker("A1", "A2");
                var d = new CommandDispatcher(fb);
                await Send(d, "place_bracket", Bracket.Replace("LTP100K1", "A1"));
                var ca = await Send(d, "cancel_all", "{\"account\":\"A1\"}");
                Eq(ca["ok"], true); Eq(Json.Obj(ca["result"])["keptProtective"], 2L);
                Eq(fb.Orders("A1").Count, 2, "stop and target of the open position must survive cancel_all"); Eq(fb.NetPos("A1"), 2);
                Eq((await Send(d, "flatten", "{\"account\":\"A1\"}"))["ok"], true);
                Eq(fb.NetPos("A1"), 0);
                var st = Json.Obj((await Send(d, "status", "{}"))["result"]);
                Eq(st["connected"], true); Eq(((List<object>)st["accounts"]).Count, 2);
                var nf = await Send(d, "flatten", "{\"account\":\"ZZZ\"}");
                Eq(nf["ok"], false); Eq(nf["unknown"], false);
            });
            T("dispatch: flatten with a contract closes only that contract", async () =>
            {
                var fb = new FakeBroker("A1");
                var d = new CommandDispatcher(fb);
                await Send(d, "place_bracket", Bracket.Replace("LTP100K1", "A1"));
                string c = fb.Orders("A1")[0].Contract;
                Eq((await Send(d, "flatten", "{\"account\":\"A1\",\"contract\":\"MGC 02-27\"}"))["ok"], true);
                Eq(fb.LastFlattenContract, "MGC 02-27");
                Eq(fb.NetPos("A1"), 2, "another contract's position must stay open"); Eq(fb.Orders("A1").Count, 2);
                Eq((await Send(d, "flatten", "{\"account\":\"A1\",\"contract\":\"" + c + "\"}"))["ok"], true);
                Eq(fb.NetPos("A1"), 0); Eq(fb.Orders("A1").Count, 0);
            });
            T("dispatch: duplicate clOrdId is refused (a blind replay cannot double the position)", async () =>
            {
                var fb = new FakeBroker();
                var d = new CommandDispatcher(fb);
                Eq((await Send(d, "place_bracket", Bracket))["ok"], true);
                var r = await Send(d, "place_bracket", Bracket);
                Eq(r["ok"], false); Eq(r["unknown"], false); Eq(fb.NetPos("LTP100K1"), 2);
            });
            T("dispatch: duplicate clOrdId refused durably (fresh dispatcher = add-on restart; filled or cancelled entry)", async () =>
            {
                var fb = new FakeBroker();
                Eq((await Send(new CommandDispatcher(fb), "place_bracket", Bracket))["ok"], true);
                fb.FillWorking("LTP100K1", "AR-abc123-T", 20150m);                       // trade over, nothing working
                var r = await Send(new CommandDispatcher(fb), "place_bracket", Bracket);
                Eq(r["ok"], false); Eq(r["unknown"], false); True(((string)r["error"]).Contains("duplicate"));
                Eq(fb.NetPos("LTP100K1"), 0);
                var fb2 = new FakeBroker();
                string lim = Bracket.Replace("\"market\"", "\"limit\",\"limitPrice\":\"19990\"");
                await Send(new CommandDispatcher(fb2), "place_bracket", lim);
                Eq((await Send(new CommandDispatcher(fb2), "cancel_order", "{\"account\":\"LTP100K1\",\"orderId\":\"AR-abc123-E\"}"))["ok"], true);
                var r2 = await Send(new CommandDispatcher(fb2), "place_bracket", lim);
                Eq(r2["ok"], false); Eq(r2["unknown"], false); Eq(fb2.Orders("LTP100K1").Count, 0);
            });
            T("dispatch: order_status reports entry, fills and protective orders (read-only)", async () =>
            {
                var fb = new FakeBroker();
                var d = new CommandDispatcher(fb);
                var none = Json.Obj((await Send(d, "order_status", "{\"account\":\"LTP100K1\",\"clOrdId\":\"abc123\"}"))["result"]);
                Eq(none["found"], false); Eq(none["filledQty"], 0L); Eq(none["avgPrice"], null);
                await Send(d, "place_bracket", Bracket);
                int calls = fb.PlaceCalls;
                var r = Json.Obj((await Send(d, "order_status", "{\"account\":\"LTP100K1\",\"clOrdId\":\"abc123\"}"))["result"]);
                Eq(r["found"], true); Eq(r["entryState"], "Filled"); Eq(r["filledQty"], 2L); Eq(r["avgPrice"], "20000");
                Eq(r["stopId"], "AR-abc123-S"); Eq(r["stopState"], "Working"); Eq(r["targetId"], "AR-abc123-T"); Eq(r["targetState"], "Working");
                Eq(fb.PlaceCalls, calls); Eq(fb.Orders("LTP100K1").Count, 2); Eq(fb.NetPos("LTP100K1"), 2);
                var bad = await Send(d, "order_status", "{\"account\":\"LTP100K1\",\"clOrdId\":\"\"}");
                Eq(bad["ok"], false); Eq(bad["unknown"], false);
                var thr = await Send(new CommandDispatcher(new ThrowingBroker(new InvalidOperationException("x"))), "order_status", "{\"account\":\"A\",\"clOrdId\":\"c\"}");
                Eq(thr["ok"], false); Eq(thr["unknown"], false);                       // a read is never "unknown"
            });
            T("dispatch: order_status answers while a mutation holds the mutex", async () =>
            {
                var release = new TaskCompletionSource<bool>();
                var d = new CommandDispatcher(new SlowBroker(release.Task), TimeSpan.FromSeconds(4));
                Task<Dictionary<string, object>> flat = Send(d, "flatten", "{\"account\":\"A\"}", "f1");
                await Task.Delay(50);
                var st = await Send(d, "order_status", "{\"account\":\"A\",\"clOrdId\":\"c\"}", "s1");
                Eq(st["ok"], true); Eq(Json.Obj(st["result"])["found"], false);
                True(!flat.IsCompleted, "flatten still running");
                release.SetResult(true); Eq((await flat)["ok"], true);
            });
            T("dispatch: cancel_order cancels a LEFTOVER stop on a flat account, never with a position open", async () =>
            {
                var fb = new FakeBroker();
                var d = new CommandDispatcher(fb);
                await Send(d, "place_bracket", Bracket);
                var open = await Send(d, "cancel_order", "{\"account\":\"LTP100K1\",\"orderId\":\"AR-abc123-S\"}");
                Eq(open["ok"], false); Eq(open["unknown"], false); Eq(fb.Orders("LTP100K1").Count, 2);
                fb.TargetFilledStopLeft("LTP100K1", 20150m);
                Eq(fb.NetPos("LTP100K1"), 0); Eq(fb.Orders("LTP100K1").Count, 1);
                Eq((await Send(d, "cancel_order", "{\"account\":\"LTP100K1\",\"orderId\":\"AR-abc123-S\"}"))["ok"], true);
                Eq(fb.Orders("LTP100K1").Count, 0);
                fb.AddManualOrder("LTP100K1", new WorkingOrderInfo { OrderId = "12345", Contract = "MNQ 12-26", Action = "Sell", Qty = 1, OrderType = "Stop", StopPrice = 19000m });
                Eq((await Send(d, "cancel_order", "{\"account\":\"LTP100K1\",\"orderId\":\"12345\"}"))["ok"], false);
            });
            T("dispatch: non-command and unreadable frames get no reply; reply echoes id", async () =>
            {
                var d = new CommandDispatcher(new FakeBroker());
                Eq(await d.HandleAsync("{\"type\":\"ping\"}"), null);
                Eq(await d.HandleAsync("not json"), null);
                Eq(await d.HandleAsync("[1]"), null);
                var r = await Send(d, "status", "{}", "id-42");
                Eq(r["id"], "id-42"); Eq(r["type"], "reply");
                var noId = Json.Obj(Json.Parse(await d.HandleAsync("{\"type\":\"cmd\",\"op\":\"status\"}")));
                Eq(noId["ok"], false);
            });
        }

        static void RegisterSafety()
        {
            T("limits: default (empty allow-list, cap 0) changes nothing", async () =>
            {
                var fb = new FakeBroker("A1", "A2");
                var d = new CommandDispatcher(fb, null, null, new SafetyLimits());
                for (int i = 0; i < 3; i++)
                {
                    await Send(d, "flatten", "{\"account\":\"A1\"}");
                    var r = await Send(d, "place_bracket", Bracket.Replace("LTP100K1", "A2").Replace("abc123", "d" + i));
                    Eq(r["ok"], true);
                    await Send(d, "flatten", "{\"account\":\"A2\"}");
                }
            });
            T("limits: account not on a non-empty allow-list is refused (not unknown), flatten/cancel still work", async () =>
            {
                var fb = new FakeBroker("A1", "A2");
                var lim = new SafetyLimits { AllowedAccounts = new List<string> { "a1" } };
                var d = new CommandDispatcher(fb, null, null, lim);
                var bad = await Send(d, "place_bracket", Bracket.Replace("LTP100K1", "A2"));
                Eq(bad["ok"], false); Eq(bad["unknown"], false); True(((string)bad["error"]).Contains("allow-list"));
                Eq(fb.PlaceCalls, 0);
                var good = await Send(d, "place_bracket", Bracket.Replace("LTP100K1", "A1"));
                Eq(good["ok"], true);
                Eq((await Send(d, "flatten", "{\"account\":\"A2\"}"))["ok"], true);
                Eq((await Send(d, "cancel_all", "{\"account\":\"A2\"}"))["ok"], true);
                Eq(fb.FlattenCalls, 1);
            });
            T("limits: daily cap refuses the next place, never flatten/cancel, resets next day", async () =>
            {
                var fb = new FakeBroker("A1", "A2");
                var day = new DateTime(2026, 12, 8, 10, 0, 0);
                var d = new CommandDispatcher(fb, null, null, new SafetyLimits { MaxOrdersPerAccountPerDay = 2 }, () => day);
                Eq((await Send(d, "place_bracket", Bracket.Replace("LTP100K1", "A1").Replace("abc123", "p1")))["ok"], true);
                await Send(d, "flatten", "{\"account\":\"A1\"}");
                Eq((await Send(d, "place_bracket", Bracket.Replace("LTP100K1", "A1").Replace("abc123", "p2")))["ok"], true);
                await Send(d, "flatten", "{\"account\":\"A1\"}");
                var over = await Send(d, "place_bracket", Bracket.Replace("LTP100K1", "A1").Replace("abc123", "p3"));
                Eq(over["ok"], false); Eq(over["unknown"], false); True(((string)over["error"]).Contains("daily order cap"));
                Eq(fb.PlaceCalls, 2);
                Eq((await Send(d, "place_bracket", Bracket.Replace("LTP100K1", "A2").Replace("abc123", "q1")))["ok"], true); // per account
                Eq((await Send(d, "flatten", "{\"account\":\"A1\"}"))["ok"], true);
                Eq((await Send(d, "cancel_all", "{\"account\":\"A1\"}"))["ok"], true);
                day = day.AddDays(1);
                Eq((await Send(d, "place_bracket", Bracket.Replace("LTP100K1", "A1").Replace("abc123", "p4")))["ok"], true);
            });
            T("limits: a malformed order is not counted against the cap", async () =>
            {
                var fb = new FakeBroker("A1");
                var d = new CommandDispatcher(fb, null, null, new SafetyLimits { MaxOrdersPerAccountPerDay = 1 });
                Eq((await Send(d, "place_bracket", Bracket.Replace("LTP100K1", "A1").Replace("\"qty\":2", "\"qty\":0")))["ok"], false);
                Eq((await Send(d, "place_bracket", Bracket.Replace("LTP100K1", "A1")))["ok"], true);
            });
            T("safety: cancel_all keeps protectives of an open position, cancels a pending entry", async () =>
            {
                var fb = new FakeBroker("A1", "A2");
                var d = new CommandDispatcher(fb);
                await Send(d, "place_bracket", Bracket.Replace("LTP100K1", "A1"));
                var r = await Send(d, "cancel_all", "{\"account\":\"A1\"}");
                Eq(Json.Obj(r["result"])["keptProtective"], 2L);
                Eq(fb.Orders("A1").Count(o => o.OrderType == "Stop"), 1);
                string lim = Bracket.Replace("LTP100K1", "A2").Replace("\"market\"", "\"limit\",\"limitPrice\":\"19990\"");
                await Send(d, "place_bracket", lim);
                var r2 = await Send(d, "cancel_all", "{\"account\":\"A2\"}");
                Eq(Json.Obj(r2["result"])["keptProtective"], 0L); Eq(fb.Orders("A2").Count, 0);
            });
            T("safety: flat account keeps no resting protective order after cancel_all", async () =>
            {
                var fb = new FakeBroker();
                var d = new CommandDispatcher(fb);
                await Send(d, "place_bracket", Bracket);
                fb.FillWorking("LTP100K1", "AR-abc123-T", 20150m); // target hit -> flat, sibling cleared
                Eq((await Send(d, "cancel_all", "{\"account\":\"LTP100K1\"}"))["ok"], true);
                Eq(fb.Orders("LTP100K1").Count, 0);
            });
            T("safety: place_bracket refused with a position or a working order on the account", async () =>
            {
                var fb = new FakeBroker();
                var d = new CommandDispatcher(fb);
                fb.ExternalFill("LTP100K1", "Buy", 1, 20000m);
                var r = await Send(d, "place_bracket", Bracket);
                Eq(r["ok"], false); Eq(r["unknown"], false); True(((string)r["error"]).Contains("position"));
                var fb2 = new FakeBroker();
                var d2 = new CommandDispatcher(fb2);
                await Send(d2, "place_bracket", Bracket.Replace("\"market\"", "\"limit\",\"limitPrice\":\"19990\""));
                var r2 = await Send(d2, "place_bracket", Bracket.Replace("abc123", "other"));
                Eq(r2["ok"], false); Eq(r2["unknown"], false); True(((string)r2["error"]).Contains("working order"));
            });
            T("safety: a mutation that outlived the timeout keeps the mutex until it really finishes", async () =>
            {
                var gate = new TaskCompletionSource<bool>();
                var sb = new SlowBroker(gate.Task);
                var d = new CommandDispatcher(sb, TimeSpan.FromMilliseconds(200));
                var first = await Send(d, "flatten", "{\"account\":\"A\"}", "c1");
                Eq(first["ok"], false); Eq(first["unknown"], true);
                await Task.Delay(250); // well past the timeout; the broker call is STILL running
                var second = await Send(d, "cancel_all", "{\"account\":\"A\"}", "c2");
                Eq(second["ok"], false); Eq(second["unknown"], false); True(((string)second["error"]).Contains("busy"));
                Eq(sb.CancelAllCalls, 0, "nothing sent to the broker while the first call runs");
                gate.SetResult(true);
                await Task.Delay(100);
                var third = await Send(d, "cancel_all", "{\"account\":\"A\"}", "c3");
                Eq(third["ok"], true); Eq(sb.CancelAllCalls, 1);
            });
        }

        sealed class SlowBroker : IBroker
        {
            readonly Task _release; public int CancelAllCalls;
            public SlowBroker(Task release) { _release = release; }
            public IReadOnlyList<string> AccountNames() => new string[0];
            public Task<IReadOnlyList<AccountSnapshot>> SnapshotAsync() => Task.FromResult<IReadOnlyList<AccountSnapshot>>(new AccountSnapshot[0]);
            public Task<BracketResult> PlaceBracketAsync(PlaceBracketRequest r) => throw new NotSupportedException();
            public Task ModifyStopAsync(string a, string o, decimal p) => Task.CompletedTask;
            public Task<int> CancelAllAsync(string a) { CancelAllCalls++; return Task.FromResult(0); }
            public Task CancelOrderAsync(string a, string o) => Task.CompletedTask;
            public Task FlattenAsync(string a, string c = null) => _release;
            public Task<OrderStatusInfo> OrderStatusAsync(string a, string c) => Task.FromResult(new OrderStatusInfo { Found = false });
            public BrokerStatus Status() => new BrokerStatus();
            public IReadOnlyList<FillEvent> SessionFills() => new FillEvent[0];
            public IReadOnlyList<PnlEvent> PnlSnapshot() => new PnlEvent[0];
            public event Action<FillEvent> FillReceived { add { } remove { } }
            public event Action<PnlEvent> PnlUpdated { add { } remove { } }
        }

        sealed class ThrowingBroker : IBroker
        {
            readonly Exception _e;
            public ThrowingBroker(Exception e) { _e = e; }
            public IReadOnlyList<string> AccountNames() => new string[0];
            public Task<IReadOnlyList<AccountSnapshot>> SnapshotAsync() { throw _e; }
            public Task<BracketResult> PlaceBracketAsync(PlaceBracketRequest r) { throw _e; }
            public Task ModifyStopAsync(string a, string o, decimal p) { throw _e; }
            public Task<int> CancelAllAsync(string a) { throw _e; }
            public Task CancelOrderAsync(string a, string o) { throw _e; }
            public Task FlattenAsync(string a, string c = null) { throw _e; }
            public Task<OrderStatusInfo> OrderStatusAsync(string a, string c) { throw _e; }
            public BrokerStatus Status() => new BrokerStatus();
            public IReadOnlyList<FillEvent> SessionFills() => new FillEvent[0];
            public IReadOnlyList<PnlEvent> PnlSnapshot() => new PnlEvent[0];
            public event Action<FillEvent> FillReceived { add { } remove { } }
            public event Action<PnlEvent> PnlUpdated { add { } remove { } }
        }

        // ---------------------------------------------------------------- relay client against a local WebSocket server
        sealed class LocalServer : IDisposable
        {
            public HttpListener L = new HttpListener();
            public int Port;
            public List<string> Hellos = new List<string>(), Histories = new List<string>();
            public Func<int, WebSocket, Task> OnConnect;   // connection number -> behaviour after hello+history
            int _n;
            public LocalServer()
            {
                var tmp = new System.Net.Sockets.TcpListener(IPAddress.Loopback, 0); tmp.Start();
                Port = ((IPEndPoint)tmp.LocalEndpoint).Port; tmp.Stop();
                L.Prefixes.Add($"http://127.0.0.1:{Port}/"); L.Start();
                Task.Run(Loop);
            }
            async Task Loop()
            {
                while (L.IsListening)
                {
                    HttpListenerContext c;
                    try { c = await L.GetContextAsync(); } catch { return; }
                    var _ = Task.Run(async () =>
                    {
                        var wsc = await c.AcceptWebSocketAsync(null);
                        int n = Interlocked.Increment(ref _n);
                        var ws = wsc.WebSocket;
                        Hellos.Add(await Read(ws));
                        if (OnConnect == null) return;
                        await OnConnect(n, ws);
                    });
                }
            }
            public static async Task<string> Read(WebSocket ws)
            {
                var buf = new byte[65536]; var sb = new StringBuilder();
                while (true)
                {
                    var r = await ws.ReceiveAsync(new ArraySegment<byte>(buf), CancellationToken.None);
                    if (r.MessageType == WebSocketMessageType.Close) return null;
                    sb.Append(Encoding.UTF8.GetString(buf, 0, r.Count));
                    if (r.EndOfMessage) return sb.ToString();
                }
            }
            public void Dispose() { try { L.Stop(); } catch { } }
        }

        static RelayOptions Opt(LocalServer s, string token = "tok-SECRET-0123456789abcdef0123456789") => new RelayOptions
        {
            Url = new Uri($"ws://127.0.0.1:{s.Port}/api/ankh/ws"), Token = token, BackoffMin = TimeSpan.FromMilliseconds(50),
            BackoffMax = TimeSpan.FromMilliseconds(200), PingEvery = TimeSpan.FromMilliseconds(100), PnlEvery = TimeSpan.FromMilliseconds(100),
        };

        static void RegisterRelay()
        {
            T("relay: refuses ws:// to a non-local host, and an empty token", () =>
            {
                var fb = new FakeBroker(); var d = new CommandDispatcher(fb);
                Throws<ArgumentException>(() => new RelayClient(new RelayOptions { Url = new Uri("ws://example.com/x"), Token = "t" }, fb, d, null));
                Throws<ArgumentException>(() => new RelayClient(new RelayOptions { Url = new Uri("http://example.com/x"), Token = "t" }, fb, d, null));
                Throws<ArgumentException>(() => new RelayClient(new RelayOptions { Url = new Uri("wss://example.com/x"), Token = "" }, fb, d, null));
                new RelayClient(new RelayOptions { Url = new Uri("wss://example.com/api/ankh/ws"), Token = "t" }, fb, d, null);
            });
            T("relay: hello, history, ping, pnl, command reply; token never logged", async () =>
            {
                string secret = "tok-SECRET-0123456789abcdef0123456789";
                var fb = new FakeBroker("LTP100K1");
                fb.ExternalFill("LTP100K1", "Buy", 1, 20000m);   // a fill before connect = history
                var logs = new List<string>();
                var frames = new List<string>();
                using var srv = new LocalServer();
                srv.OnConnect = async (n, ws) =>
                {
                    await ws.SendAsync(Encoding.UTF8.GetBytes("{\"type\":\"cmd\",\"id\":\"q1\",\"op\":\"status\",\"args\":{}}"), WebSocketMessageType.Text, true, CancellationToken.None);
                    while (ws.State == WebSocketState.Open) { var m = await LocalServer.Read(ws); if (m == null) break; lock (frames) frames.Add(m); }
                };
                var rc = new RelayClient(Opt(srv, secret), fb, new CommandDispatcher(fb), s => { lock (logs) logs.Add(s); });
                using var cts = new CancellationTokenSource();
                var run = rc.RunAsync(cts.Token);
                await Until(() => { lock (frames) return frames.Any(f => f.Contains("\"reply\"")) && frames.Count(f => f.Contains("\"ping\"")) >= 1 && frames.Count(f => f.Contains("\"pnl\"")) >= 2; });
                var hello = Json.Obj(Json.Parse(srv.Hellos[0]));
                Eq(hello["type"], "hello"); Eq(hello["token"], secret); Eq(hello["version"], "0.1.0");
                Eq(((List<object>)hello["accounts"])[0], "LTP100K1");
                lock (frames)
                {
                    Eq(Json.Obj(Json.Parse(frames[0]))["type"], "history");     // history comes right after hello
                    Eq(((List<object>)Json.Obj(Json.Parse(frames[0]))["fills"]).Count, 1);
                    var reply = Json.Obj(Json.Parse(frames.First(f => f.Contains("\"reply\""))));
                    Eq(reply["id"], "q1"); Eq(reply["ok"], true);
                }
                fb.ExternalFill("LTP100K1", "Sell", 1, 20010m);              // live fill push
                await Until(() => { lock (frames) return frames.Any(f => f.Contains("\"type\":\"fill\"")); });
                cts.Cancel(); await run;
                lock (logs) True(!logs.Any(l => l.Contains(secret)), "token leaked into log");
                True(!rc.StatusText.Contains(secret));
            });
            T("relay: stops for good on 4401 / 4403 / 4409 and says why", async () =>
            {
                foreach (int code in new[] { 4401, 4403, 4409 })
                {
                    var fb = new FakeBroker();
                    using var srv = new LocalServer();
                    srv.OnConnect = (n, ws) => ws.CloseAsync((WebSocketCloseStatus)code, "x", CancellationToken.None);
                    var rc = new RelayClient(Opt(srv), fb, new CommandDispatcher(fb), null);
                    var run = rc.RunAsync(CancellationToken.None);
                    await Task.WhenAny(run, Task.Delay(5000));
                    True(run.IsCompleted, "client must stop on " + code);
                    Eq(rc.State, RelayState.Stopped); Eq(rc.FatalCode, code);
                    True(rc.StatusText.Contains(code.ToString()), rc.StatusText);
                    await Task.Delay(400);
                    Eq(srv.Hellos.Count, 1, "no reconnect after " + code);
                }
            });
            T("relay: reconnects with backoff after a drop and replays history incl. fills from the gap", async () =>
            {
                var fb = new FakeBroker();
                var histories = new List<int>();
                using var srv = new LocalServer();
                srv.OnConnect = async (n, ws) =>
                {
                    var h = Json.Obj(Json.Parse(await LocalServer.Read(ws)));
                    lock (histories) histories.Add(((List<object>)h["fills"]).Count);
                    if (n == 1) { await ws.CloseAsync((WebSocketCloseStatus)1012, "restart", CancellationToken.None); return; } // server restarts
                    while (ws.State == WebSocketState.Open) { if (await LocalServer.Read(ws) == null) break; }
                };
                fb.ExternalFill("LTP100K1", "Buy", 1, 20000m);
                var op = Opt(srv); op.BackoffMin = op.BackoffMax = TimeSpan.FromMilliseconds(500);
                var rc = new RelayClient(op, fb, new CommandDispatcher(fb), null);
                using var cts = new CancellationTokenSource();
                var run = rc.RunAsync(cts.Token);
                await Until(() => { lock (histories) return histories.Count >= 1; });
                await Until(() => rc.State == RelayState.Waiting, 3000);
                fb.ExternalFill("LTP100K1", "Sell", 1, 20005m);               // happens while the socket is down
                await Until(() => { lock (histories) return histories.Count >= 2; });
                lock (histories) { Eq(histories[0], 1); Eq(histories[1], 2); }
                Eq(srv.Hellos.Count >= 2, true);
                cts.Cancel(); await run;
            });
        }

        static void RegisterRelay2()
        {
            T("relay: 4409 right after our own drop is retried (stale socket on the server), then connects", async () =>
            {
                var fb = new FakeBroker();
                using var srv = new LocalServer();
                srv.OnConnect = async (n, ws) =>
                {
                    await LocalServer.Read(ws); // history
                    if (n == 1) { await Task.Delay(2300); await ws.CloseAsync((WebSocketCloseStatus)1012, "restart", CancellationToken.None); }
                    else if (n == 2) await ws.CloseAsync((WebSocketCloseStatus)4409, "busy", CancellationToken.None);
                    else while (ws.State == WebSocketState.Open) { if (await LocalServer.Read(ws) == null) break; }
                };
                var op = Opt(srv); op.StaleDelay = TimeSpan.FromMilliseconds(100);
                var rc = new RelayClient(op, fb, new CommandDispatcher(fb), null);
                using var cts = new CancellationTokenSource();
                var run = rc.RunAsync(cts.Token);
                await Until(() => rc.Connects >= 3 && rc.State == RelayState.Connected, 5000);
                Eq(rc.FatalCode, 0);
                cts.Cancel(); await run;
            });
            T("wire: pong echoes the ping's t; anything else gets no answer", () =>
            {
                Eq(Wire.Pong("{\"type\":\"ping\",\"t\":1734200000123}"), "{\"type\":\"pong\",\"t\":1734200000123}");
                foreach (string f in new[] { "{\"type\":\"ping\"}", "{\"type\":\"ping\",\"t\":\"x\"}", "{\"type\":\"ping\",\"t\":1.5}", "{\"type\":\"cmd\",\"t\":1}", "garbage", "[1]", "{\"type\":5}" })
                    Eq(Wire.Pong(f), null, f);
            });
            T("relay: answers the app's ping with pong over the socket", async () =>
            {
                var fb = new FakeBroker();
                var frames = new List<string>();
                using var srv = new LocalServer();
                srv.OnConnect = async (n, ws) =>
                {
                    await ws.SendAsync(Encoding.UTF8.GetBytes("{\"type\":\"ping\",\"t\":42}"), WebSocketMessageType.Text, true, CancellationToken.None);
                    while (ws.State == WebSocketState.Open) { var m = await LocalServer.Read(ws); if (m == null) break; lock (frames) frames.Add(m); }
                };
                var rc = new RelayClient(Opt(srv), fb, new CommandDispatcher(fb), null);
                using var cts = new CancellationTokenSource();
                var run = rc.RunAsync(cts.Token);
                await Until(() => { lock (frames) return frames.Contains("{\"type\":\"pong\",\"t\":42}"); });
                cts.Cancel(); await run;
            });
            T("relay: watchdog aborts a silent socket and reconnects; frames keep it alive", async () =>
            {
                var fb = new FakeBroker();
                using var srv = new LocalServer();
                srv.OnConnect = async (n, ws) =>
                {
                    if (n >= 2) // keeps talking: must NOT be aborted
                        while (ws.State == WebSocketState.Open)
                        {
                            try { await ws.SendAsync(Encoding.UTF8.GetBytes("{\"type\":\"ping\",\"t\":1}"), WebSocketMessageType.Text, true, CancellationToken.None); }
                            catch { break; }
                            await Task.Delay(100);
                        }
                    // n == 1: one app ping (arms the watchdog), then silence (half-open link)
                    if (n == 1) await ws.SendAsync(Encoding.UTF8.GetBytes("{\"type\":\"ping\",\"t\":1}"), WebSocketMessageType.Text, true, CancellationToken.None);
                };
                var op = Opt(srv); op.DeadAfter = TimeSpan.FromMilliseconds(500);
                var rc = new RelayClient(op, fb, new CommandDispatcher(fb), null);
                using var cts = new CancellationTokenSource();
                var run = rc.RunAsync(cts.Token);
                await Until(() => rc.Connects >= 2 && rc.State == RelayState.Connected, 5000);
                Eq(rc.WatchdogAborts, 1);
                await Task.Delay(1500);
                Eq(rc.WatchdogAborts, 1, "a talking link is never aborted"); Eq(rc.Connects, 2);
                cts.Cancel(); await run;
            });
            T("relay: watchdog stays off when the app never pings (older app)", async () =>
            {
                var fb = new FakeBroker();
                using var srv = new LocalServer();
                srv.OnConnect = (n, ws) => Task.CompletedTask; // never sends a frame
                var op = Opt(srv); op.DeadAfter = TimeSpan.FromMilliseconds(300);
                var rc = new RelayClient(op, fb, new CommandDispatcher(fb), null);
                using var cts = new CancellationTokenSource();
                var run = rc.RunAsync(cts.Token);
                await Until(() => rc.State == RelayState.Connected, 5000);
                await Task.Delay(1200);
                Eq(rc.WatchdogAborts, 0, "no ping from the app: no watchdog abort"); Eq(rc.Connects, 1);
                cts.Cancel(); await run;
            });
            T("relay: reconnect backoff has bounded jitter", () =>
            {
                var o = new RelayOptions { BackoffMin = TimeSpan.FromSeconds(1), BackoffMax = TimeSpan.FromSeconds(30) };
                Eq(RelayClient.BackoffMs(o, 0, 0.5), 1000.0);
                Eq(RelayClient.BackoffMs(o, 0, 0.0), 800.0);
                True(Math.Abs(RelayClient.BackoffMs(o, 0, 0.999999) - 1200.0) < 0.01);
                Eq(RelayClient.BackoffMs(o, 20, 0.5), 30000.0);
                True(RelayClient.BackoffMs(o, 20, 0.999999) <= 36000.0);
                o.Jitter = 0; Eq(RelayClient.BackoffMs(o, 2, 0.9), 4000.0);
            });
        }

        static void RegisterSelfTest()
        {
            T("guard: default refuses any position or working order", () =>
            {
                Eq(BracketGuard.Check(false, true, 0, new KeyValuePair<string, string>[0]), null);
                True(BracketGuard.Check(false, true, 1, new KeyValuePair<string, string>[0]) != null);
                True(BracketGuard.Check(false, true, 0, new[] { new KeyValuePair<string, string>("AR-x-S", "Sell") }) != null);
            });
            T("guard: add-on allowed beside same-direction position and our own orders", () =>
            {
                var own = new[] { new KeyValuePair<string, string>("AR-a-S", "Sell"), new KeyValuePair<string, string>("AR-a-T", "Sell"), new KeyValuePair<string, string>("AR-a-E", "Buy") };
                Eq(BracketGuard.Check(true, true, 2, own), null);
                Eq(BracketGuard.Check(true, true, 0, own), null); // leg A entry still working
                Eq(BracketGuard.Check(true, false, -1, new[] { new KeyValuePair<string, string>("AR-b-S", "Buy") }), null);
            });
            T("guard: add-on never hedges and never stacks on foreign orders", () =>
            {
                True(BracketGuard.Check(true, false, 1, new KeyValuePair<string, string>[0]) != null);  // short beside long
                True(BracketGuard.Check(true, true, -2, new KeyValuePair<string, string>[0]) != null);  // long beside short
                True(BracketGuard.Check(true, true, 0, new[] { new KeyValuePair<string, string>("AR-c-E", "Sell") }) != null); // opposite entry
                True(BracketGuard.Check(true, true, 1, new[] { new KeyValuePair<string, string>("12345", "Sell") }) != null);  // manual order
            });
            T("dispatcher: addOn flag reaches the broker, absent = false", async () =>
            {
                var fb = new FakeBroker("Sim101");
                var d = new CommandDispatcher(fb, null, () => 2026);
                string args = "{\"account\":\"Sim101\",\"contract\":\"MNQ 12-26\",\"action\":\"buy\",\"qty\":1,\"orderType\":\"market\",\"stopLoss\":\"100\",\"takeProfit\":\"200\",\"clOrdId\":\"A1\"";
                await Send(d, "place_bracket", args + "}", "c1");
                Eq(fb.LastBracket.AddOn, false);
                var r = await Send(d, "place_bracket", args.Replace("A1", "A2") + ",\"addOn\":true}", "c2");
                Eq(fb.LastBracket.AddOn, true);
                Eq(r["ok"], true, "same-direction add-on accepted beside the first leg");
                var r3 = await Send(d, "place_bracket", args.Replace("A1", "A3").Replace("\"buy\"", "\"sell\"").Replace("\"100\"", "\"300\"") + ",\"addOn\":true}", "c3");
                Eq(r3["ok"], false, "opposite add-on refused");
            });
            T("selftest: only Sim accounts are allowed", () =>
            {
                True(SelfTestRunner.AccountAllowed("Sim101") && SelfTestRunner.AccountAllowed("sim102") && SelfTestRunner.AccountAllowed("Playback101"));
                foreach (string n in new[] { "LTP100K1", "LucidSim", "", null, "Live1", "1Sim101", "Playback102", "LucidPlayback101" }) True(!SelfTestRunner.AccountAllowed(n), n);
            });
            T("selftest: refuses a Lucid account and sends nothing", async () =>
            {
                var fb = new FakeBroker("LTP100K1");
                var lines = new List<string>();
                var r = new SelfTestRunner(fb, c => 20000m, null, lines.Add);
                True(!await r.RunAsync("LTP100K1", null));
                Eq(fb.PlaceCalls + fb.FlattenCalls + fb.CancelAllCalls + fb.ModifyCalls, 0);
                True(lines.Any(l => l.StartsWith("REFUSED")));
            });
            T("selftest: passes every step against the FakeBroker", async () =>
            {
                var fb = new FakeBroker("Sim101");
                var lines = new List<string>();
                var r = new SelfTestRunner(fb, c => fb.LastPrice, (a, id) => "OCO-1", lines.Add, null, 0.25m, 2000);
                bool ok = await r.RunAsync("Sim101", null);
                True(ok, string.Join("\n", lines));
                True(lines.Count(l => l.StartsWith("PASS")) >= 15 && lines.Last().StartsWith("ALL"), string.Join("\n", lines));
                Eq(fb.NetPos("Sim101"), 0); Eq(fb.Orders("Sim101").Count, 0);
                True(lines.Any(l => l.Contains("KEPT both protective")) && lines.Any(l => l.Contains("refused while a position")));
            });
            T("selftest: a failing step stops the run and flattens", async () =>
            {
                var fb = new FakeBroker("Sim101");
                var lines = new List<string>();
                var r = new SelfTestRunner(fb, c => fb.LastPrice, null, lines.Add, null, 0.25m, 500);
                fb.FailNext = "boom"; // the first order command is rejected
                bool ok = await r.RunAsync("Sim101", null);
                True(!ok && lines.Any(l => l.StartsWith("STOPPED")) && lines.Any(l => l.StartsWith("Flattened")), string.Join("\n", lines));
                Eq(fb.NetPos("Sim101"), 0); Eq(fb.Orders("Sim101").Count, 0);
            });
            T("selftest: no price and no reference price fails cleanly", async () =>
            {
                var fb = new FakeBroker("Sim101");
                var lines = new List<string>();
                True(!await new SelfTestRunner(fb, c => null, null, lines.Add).RunAsync("Sim101", null));
                True(lines.Any(l => l.Contains("no market price")));
                Eq(fb.PlaceCalls, 0);
            });
            T("contract: front quarterly roll", () =>
            {
                Eq(ContractMap.FrontQuarterly("MNQ", new DateTime(2026, 12, 4)), "MNQ 12-26");  // third Friday is the 18th, roll on the 10th
                Eq(ContractMap.FrontQuarterly("MNQ", new DateTime(2026, 12, 12)), "MNQ 03-27");
                Eq(ContractMap.FrontQuarterly("MNQ", new DateTime(2026, 11, 20)), "MNQ 12-26");
                Eq(ContractMap.FrontQuarterly("MNQ", new DateTime(2026, 1, 5)), "MNQ 03-26");
                Eq(ContractMap.FrontQuarterly("MNQ", new DateTime(2026, 6, 10)), "MNQ 06-26");
                Eq(ContractMap.FrontQuarterly("MNQ", new DateTime(2026, 6, 12)), "MNQ 09-26");
                Eq(string.Join(",", ContractMap.SelfTestCandidates("MNQ", new DateTime(2026, 12, 14))), "MNQ 03-27,MNQ 12-26"); // roll week: older month still trades
                Eq(string.Join(",", ContractMap.SelfTestCandidates("MNQ", new DateTime(2026, 12, 18))), "MNQ 03-27,MNQ 12-26"); // expiry day
                Eq(string.Join(",", ContractMap.SelfTestCandidates("MNQ", new DateTime(2026, 12, 19))), "MNQ 03-27");
                Eq(string.Join(",", ContractMap.SelfTestCandidates("MNQ", new DateTime(2026, 11, 20))), "MNQ 12-26");
                Eq(string.Join(",", ContractMap.SelfTestCandidates("MNQ", new DateTime(2026, 1, 5))), "MNQ 03-26");
            });
        }

        static async Task Until(Func<bool> c, int ms = 5000)
        {
            var end = DateTime.UtcNow.AddMilliseconds(ms);
            while (DateTime.UtcNow < end) { if (c()) return; await Task.Delay(20); }
            if (!c()) throw new Exception("timeout waiting for condition");
        }
    }
}
