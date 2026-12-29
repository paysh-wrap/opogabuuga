// A4 self-test: drives an IBroker through the whole command set on a NinjaTrader SIM account and reports PASS/FAIL per step.
// It refuses any account that is not "Sim..." so it can never touch a Lucid account. Runs against NtBroker inside NinjaTrader
// and against FakeBroker in the unit tests. Any FAIL stops the test and flattens the account.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Threading.Tasks;

namespace AnkhReflect.Core
{
    public sealed class SelfTestRunner
    {
        sealed class StepFailed : Exception { public StepFailed(string m) : base(m) { } }

        readonly IBroker _b;
        Func<string, decimal?> _lastPrice;
        readonly Func<string, string, string> _ocoOf;
        readonly Action<string> _report;
        readonly Func<DateTime> _now;
        readonly decimal _tick;
        readonly int _waitMs;
        string _acct, _contract, _run;
        int _seq, _stepNo;

        /// <param name="lastPrice">NT contract name -> last traded price (null when no market data).</param>
        /// <param name="ocoOf">(account, orderId) -> OCO id of that working order, or null when unknown. May be null: OCO step is then skipped.</param>
        public SelfTestRunner(IBroker broker, Func<string, decimal?> lastPrice, Func<string, string, string> ocoOf, Action<string> report,
            Func<DateTime> now = null, decimal tick = 0.25m, int waitMs = 10000)
        {
            _b = broker; _lastPrice = lastPrice; _ocoOf = ocoOf; _report = report ?? (s => { });
            _now = now ?? (() => DateTime.UtcNow); _tick = tick; _waitMs = waitMs;
        }

        /// <summary>Only NinjaTrader's simulation accounts: "Sim101", "Sim102", ... or the Playback connection's "Playback101". Never anything else.</summary>
        public static bool AccountAllowed(string name)
        {
            return !string.IsNullOrEmpty(name) && (name.StartsWith("Sim", StringComparison.OrdinalIgnoreCase)
                || string.Equals(name, "Playback101", StringComparison.OrdinalIgnoreCase));
        }

        void Pass(string what, string detail) { _stepNo++; _report("PASS  " + _stepNo + ". " + what + (detail.Length > 0 ? " - " + detail : "")); }
        void Need(bool ok, string what, string detail)
        {
            if (!ok) { _stepNo++; _report("FAIL  " + _stepNo + ". " + what + " - " + detail); throw new StepFailed(what); }
            Pass(what, detail);
        }

        decimal Round(decimal x) { return Math.Round(x / _tick, MidpointRounding.AwayFromZero) * _tick; }
        string NewId() { return "selftest-" + _run + "-" + (++_seq); }

        AccountSnapshot Snap(IReadOnlyList<AccountSnapshot> all)
        {
            AccountSnapshot a = all.FirstOrDefault(x => string.Equals(x.Name, _acct, StringComparison.OrdinalIgnoreCase));
            if (a == null) throw new StepFailed("account " + _acct + " not in snapshot");
            if (!string.IsNullOrEmpty(a.Error)) throw new StepFailed("account error: " + a.Error);
            return a;
        }

        int Net(AccountSnapshot a) { return a.Positions.Where(p => p.Contract == _contract || p.Symbol == "MNQ").Sum(p => p.NetPos); }

        async Task<AccountSnapshot> WaitFor(Func<AccountSnapshot, bool> cond)
        {
            DateTime end = DateTime.UtcNow.AddMilliseconds(_waitMs);
            AccountSnapshot a = null;
            while (true)
            {
                a = Snap(await _b.SnapshotAsync());
                if (cond(a) || DateTime.UtcNow > end) return a;
                await Task.Delay(100);
            }
        }

        decimal Price()
        {
            decimal? p = _lastPrice(_contract);
            if (!p.HasValue || p.Value <= 0) throw new StepFailed("no market price for " + _contract + " (connect Simulated Data Feed, or start Playback on a date with " + _contract + " data)");
            return p.Value;
        }

        string Describe(AccountSnapshot a)
        {
            return "net " + Net(a) + ", positions [" + string.Join("; ", a.Positions.Select(p => p.Contract + "/" + p.Symbol + " " + p.NetPos)) + "], orders [" + string.Join("; ", a.WorkingOrders.Select(o => o.OrderType + " " + o.Action + " " + o.Qty + " @" + (o.StopPrice ?? o.Price))) + "]";
        }

        PlaceBracketRequest Req(string id, string action, string type, decimal stop, decimal tp, decimal? limit)
        {
            return new PlaceBracketRequest { Account = _acct, Contract = _contract, Action = action, Qty = 1, OrderType = type, LimitPrice = limit, StopLoss = stop, TakeProfit = tp, ClOrdId = id };
        }

        static bool Has(AccountSnapshot a, string type, string action, decimal px, bool stopType)
        {
            return a.WorkingOrders.Any(o => o.OrderType == type && o.Action == action && o.Qty == 1 && (stopType ? o.StopPrice : o.Price) == px);
        }

        async Task OpenAndCheck(bool longSide, decimal p, string label)
        {
            string id = NewId();
            decimal stop = Round(longSide ? p - 40 : p + 40), tp = Round(longSide ? p + 80 : p - 80);
            BracketResult r = await _b.PlaceBracketAsync(Req(id, longSide ? "buy" : "sell", "market", stop, tp, null));
            Need(r.OrderId == "AR-" + id + "-E" && r.StopId == "AR-" + id + "-S" && r.TpId == "AR-" + id + "-T", label + ": bracket accepted with 3 ids", r.OrderId + " " + r.StopId + " " + r.TpId);
            _lastIds = r;
            string exitAct = longSide ? "Sell" : "Buy";
            int want = longSide ? 1 : -1;
            AccountSnapshot a = await WaitFor(x => Net(x) == want && Has(x, "Stop", exitAct, stop, true) && Has(x, "Limit", exitAct, tp, false));
            Need(Net(a) == want, label + ": entry filled, position " + want, Describe(a) + (_acct.StartsWith("Playback", StringComparison.OrdinalIgnoreCase) ? " (Playback fills only while it is PLAYING: press Play in Playback Control, or use Simulated Data Feed)" : ""));
            Need(Has(a, "Stop", exitAct, stop, true) && Has(a, "Limit", exitAct, tp, false), label + ": stop @" + stop + " and target @" + tp + " working (" + exitAct + " x1)", Describe(a));
        }
        BracketResult _lastIds;

        async Task FlattenAndCheck(string label)
        {
            await _b.FlattenAsync(_acct);
            AccountSnapshot a = await WaitFor(x => Net(x) == 0 && x.WorkingOrders.Count == 0);
            Need(Net(a) == 0 && a.WorkingOrders.Count == 0, label + ": flat and no working orders", Describe(a));
        }

        /// <summary>Returns true when every step passed. On any FAIL the account is flattened.</summary>
        public async Task<bool> RunAsync(string account, decimal? referencePrice, string contract = null)
        {
            _acct = account; _stepNo = 0; _seq = 0; _run = _now().ToString("HHmmss", CultureInfo.InvariantCulture);
            _report("AnkhReflect self-test " + _now().ToString("s", CultureInfo.InvariantCulture) + "Z  account " + account);
            if (!AccountAllowed(account)) { _report("REFUSED  " + account + " is not a Sim account. The self-test only runs on Sim101/Sim*/Playback101."); return false; }
            bool touched = false;
            try
            {
                if (!_b.AccountNames().Any(n => string.Equals(n, account, StringComparison.OrdinalIgnoreCase)))
                    throw new StepFailed("account " + account + " is not visible in NinjaTrader");
                // the given contract, else the first candidate with a price (roll week: the older month may be the one with data)
                IReadOnlyList<string> cands = ContractMap.SelfTestCandidates("MNQ", _now());
                _contract = contract ?? cands.FirstOrDefault(c => { decimal? v = _lastPrice == null ? null : _lastPrice(c); return v.HasValue && v.Value > 0; }) ?? cands[0];
                AccountSnapshot a0 = Snap(await _b.SnapshotAsync());
                Need(a0.NetLiq.HasValue, "snapshot readable", "netLiq " + a0.NetLiq + ", openPnl " + a0.OpenPnl + ", contract " + _contract);
                Need(a0.Positions.Count == 0 && a0.WorkingOrders.Count == 0, "account starts flat with no working orders", Describe(a0) + " (the test refuses to start otherwise: clear Sim101 first)");
                _lastPrice = _lastPrice ?? (c => null);
                if (!referencePrice.HasValue)
                {
                    // the add-on subscribed on the first lookup; give the feed up to 15 s to deliver a tick
                    DateTime until = DateTime.UtcNow.AddSeconds(15);
                    while (DateTime.UtcNow < until) { decimal? v = _lastPrice(_contract); if (v.HasValue && v.Value > 0) break; await Task.Delay(250); }
                }
                Func<decimal> px = () => referencePrice ?? Price();
                touched = true;

                // 1. long market bracket
                decimal p = px();
                await OpenAndCheck(true, p, "long market bracket");
                BracketResult br = _lastIds;
                if (_ocoOf != null)
                {
                    string o1 = _ocoOf(_acct, br.StopId), o2 = _ocoOf(_acct, br.TpId);
                    Need(!string.IsNullOrEmpty(o1) && o1 == o2, "stop and target share one OCO id", "stop oco=" + o1 + " target oco=" + o2);
                }
                else Pass("OCO check", "skipped (no OCO accessor)");

                // 2. modify stop
                decimal newStop = Round(p - 30);
                await _b.ModifyStopAsync(_acct, br.StopId, newStop);
                AccountSnapshot am = await WaitFor(x => Has(x, "Stop", "Sell", newStop, true));
                Need(Has(am, "Stop", "Sell", newStop, true), "modify stop to " + newStop + " verified by snapshot", Describe(am));

                // 3. cancel_all keeps protectives
                int kept = await _b.CancelAllAsync(_acct);
                AccountSnapshot ac = Snap(await _b.SnapshotAsync());
                Need(kept == 2 && ac.WorkingOrders.Count == 2 && Net(ac) == 1, "cancel_all KEPT both protective orders (kept=" + kept + ")", Describe(ac));

                // 4. flatten
                await FlattenAndCheck("flatten");

                // 5. far limit bracket + cancel_order on its entry
                p = px();
                decimal lim = Round(p - 300), lstop = Round(p - 340), ltp = Round(p - 220);
                string lid = NewId();
                BracketResult lr = await _b.PlaceBracketAsync(Req(lid, "buy", "limit", lstop, ltp, lim));
                AccountSnapshot al = await WaitFor(x => x.WorkingOrders.Count == 1);
                Need(Net(al) == 0 && Has(al, "Limit", "Buy", lim, false), "far limit entry @" + lim + " is working, nothing filled", Describe(al));
                await _b.CancelOrderAsync(_acct, lr.OrderId);
                AccountSnapshot ald = await WaitFor(x => x.WorkingOrders.Count == 0);
                Need(ald.WorkingOrders.Count == 0 && Net(ald) == 0, "cancel_order removed the unfilled entry", Describe(ald));

                // 6. place_bracket refused while a position exists
                p = px();
                await OpenAndCheck(true, p, "second long bracket");
                bool refused = false; string why = "";
                try { await _b.PlaceBracketAsync(Req(NewId(), "buy", "market", Round(p - 40), Round(p + 80), null)); }
                catch (BrokerException e) { refused = !e.Unknown; why = e.Message; }
                AccountSnapshot ar = Snap(await _b.SnapshotAsync());
                Need(refused && Net(ar) == 1 && ar.WorkingOrders.Count == 2, "place_bracket refused while a position exists (known refusal)", refused ? why : "NOT refused: " + Describe(ar));
                await FlattenAndCheck("flatten");

                // 7. short bracket (SellShort) + flatten
                p = px();
                await OpenAndCheck(false, p, "short (SellShort) bracket");
                await FlattenAndCheck("flatten short");

                _report("ALL " + _stepNo + " STEPS PASSED");
                return true;
            }
            catch (Exception e)
            {
                string msg = e is StepFailed ? e.Message : e.GetType().Name + ": " + e.Message;
                _report("STOPPED  " + msg);
                if (touched)
                {
                    try { await _b.FlattenAsync(_acct); _report("Flattened " + _acct + " after the failure."); }
                    catch (Exception fe) { _report("COULD NOT FLATTEN " + _acct + ": " + fe.Message + ". Close it by hand."); }
                }
                return false;
            }
        }
    }
}
