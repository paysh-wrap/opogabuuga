// In-memory IBroker used by the unit tests and by the interop driver. It behaves like a small NinjaTrader:
// market entries fill at once, protective orders are created after the entry fills, protective orders cannot be
// cancelled one by one, and failures can be injected (known failure, or "threw after submit" = unknown outcome).
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using AnkhReflect.Core;

namespace AnkhReflect.Tests
{
    public sealed class FakeBroker : IBroker
    {
        sealed class Acct
        {
            public string Name;
            public decimal Cash = 25000m;
            public int NetPos;
            public decimal AvgPrice;
            public string Contract = "MNQ 12-26";
            public List<WorkingOrderInfo> Orders = new List<WorkingOrderInfo>();
            public Dictionary<string, string> Done = new Dictionary<string, string>(); // order id -> final state (Filled/Cancelled)
        }

        readonly object _gate = new object();
        readonly Dictionary<string, Acct> _accts = new Dictionary<string, Acct>(StringComparer.OrdinalIgnoreCase);
        readonly List<FillEvent> _fills = new List<FillEvent>();
        int _exec;

        public decimal LastPrice = 20000m;
        public decimal PointValue = 2m; // MNQ
        public bool ConnectedFlag = true;
        public int PlaceCalls, ModifyCalls, FlattenCalls, CancelAllCalls;
        public PlaceBracketRequest LastBracket;

        // failure injection (consumed by the next matching call)
        public string FailNext;               // BrokerException(known) on the next mutation
        public bool ThrowAfterSubmitNext;     // record the action, then throw a plain exception (outcome unknown)
        public bool HangNextMutation;         // never complete

        public event Action<FillEvent> FillReceived;
        public event Action<PnlEvent> PnlUpdated;

        public FakeBroker(params string[] accounts)
        {
            foreach (string a in accounts.Length == 0 ? new[] { "LTP100K1" } : accounts) _accts[a] = new Acct { Name = a };
        }

        public IReadOnlyList<string> AccountNames() { lock (_gate) return _accts.Values.Select(a => a.Name).ToList(); }
        public BrokerStatus Status() { lock (_gate) return new BrokerStatus { Connected = ConnectedFlag, Accounts = _accts.Values.Select(a => a.Name).ToList() }; }
        public IReadOnlyList<FillEvent> SessionFills() { lock (_gate) return _fills.ToList(); }

        Acct Get(string name)
        {
            Acct a;
            if (!_accts.TryGetValue(name, out a)) throw new BrokerException("account " + name + " not found in NinjaTrader", false);
            return a;
        }

        decimal? Open(Acct a) { return a.NetPos == 0 ? 0m : (LastPrice - a.AvgPrice) * a.NetPos * PointValue; }

        public IReadOnlyList<PnlEvent> PnlSnapshot()
        {
            lock (_gate)
                return _accts.Values.Select(a => new PnlEvent { Account = a.Name, NetLiq = a.Cash + Open(a), OpenPnl = Open(a), Timestamp = DateTime.UtcNow }).ToList();
        }

        public Task<IReadOnlyList<AccountSnapshot>> SnapshotAsync()
        {
            lock (_gate)
            {
                var l = new List<AccountSnapshot>();
                foreach (Acct a in _accts.Values)
                {
                    var s = new AccountSnapshot { Name = a.Name, NetLiq = a.Cash + Open(a), OpenPnl = Open(a) };
                    if (a.NetPos != 0)
                        s.Positions.Add(new PositionInfo { Symbol = ContractMap.Root(a.Contract), Contract = a.Contract, NetPos = a.NetPos, NetPrice = a.AvgPrice });
                    s.WorkingOrders.AddRange(a.Orders.Select(o => Clone(o)));
                    l.Add(s);
                }
                return Task.FromResult<IReadOnlyList<AccountSnapshot>>(l);
            }
        }

        static WorkingOrderInfo Clone(WorkingOrderInfo o)
        {
            return new WorkingOrderInfo { OrderId = o.OrderId, Contract = o.Contract, Action = o.Action, Qty = o.Qty, OrderType = o.OrderType, Price = o.Price, StopPrice = o.StopPrice };
        }

        async Task Gate()
        {
            if (HangNextMutation) { HangNextMutation = false; await Task.Delay(TimeSpan.FromMinutes(5)); }
            if (FailNext != null) { string m = FailNext; FailNext = null; throw new BrokerException(m, false); }
        }

        public async Task<BracketResult> PlaceBracketAsync(PlaceBracketRequest r)
        {
            PlaceCalls++;
            LastBracket = r;
            await Gate();
            lock (_gate)
            {
                Acct a = Get(r.Account);
                string why = BracketGuard.Check(r.AddOn, r.Action == "buy", a.NetPos, a.Orders.Select(o => new KeyValuePair<string, string>(o.OrderId, o.Action)));
                if (why != null) throw new BrokerException("account " + why, false);
                string e = "AR-" + r.ClOrdId + "-E", s = "AR-" + r.ClOrdId + "-S", t = "AR-" + r.ClOrdId + "-T";
                if (a.Orders.Any(o => o.OrderId == e) || a.Done.ContainsKey(e) || _fills.Any(f => f.OrderId == e))
                    throw new BrokerException("duplicate clOrdId " + r.ClOrdId + ": refusing to place twice", false);
                bool buy = r.Action == "buy";
                a.Contract = r.Contract;
                var entry = new WorkingOrderInfo { OrderId = e, Contract = r.Contract, Action = buy ? "Buy" : "Sell", Qty = r.Qty, OrderType = r.OrderType == "limit" ? "Limit" : "Market", Price = r.LimitPrice };
                a.Orders.Add(entry);
                if (r.OrderType == "market") FillLocked(a, entry, LastPrice);
                else { /* limit: protective orders appear when the entry fills (FillWorking) */ }
                if (ThrowAfterSubmitNext) { ThrowAfterSubmitNext = false; throw new InvalidOperationException("link dropped after submit"); }
                return new BracketResult { OrderId = e, StopId = s, TpId = t };
            }
        }

        void FillLocked(Acct a, WorkingOrderInfo o, decimal price)
        {
            a.Orders.Remove(o);
            a.Done[o.OrderId] = "Filled";
            ApplyFill(a, o.OrderId, o.Action, o.Qty, price, o.Contract);
            if (o.OrderId.EndsWith("-E"))
            {
                string stem = o.OrderId.Substring(0, o.OrderId.Length - 2);
                bool buy = o.Action == "Buy";
                string opp = buy ? "Sell" : "Buy";
                PlaceBracketRequest r = LastBracket;
                a.Orders.Add(new WorkingOrderInfo { OrderId = stem + "-S", Contract = o.Contract, Action = opp, Qty = o.Qty, OrderType = "Stop", StopPrice = r.StopLoss });
                a.Orders.Add(new WorkingOrderInfo { OrderId = stem + "-T", Contract = o.Contract, Action = opp, Qty = o.Qty, OrderType = "Limit", Price = r.TakeProfit });
            }
        }

        void ApplyFill(Acct a, string orderId, string action, int qty, decimal price, string contract)
        {
            int signed = action == "Buy" ? qty : -qty;
            if (a.NetPos == 0 || Math.Sign(a.NetPos) == Math.Sign(signed))
                a.AvgPrice = (a.AvgPrice * Math.Abs(a.NetPos) + price * qty) / (Math.Abs(a.NetPos) + qty);
            else
            {
                int closed = Math.Min(Math.Abs(a.NetPos), qty);
                a.Cash += (price - a.AvgPrice) * Math.Sign(a.NetPos) * closed * PointValue;
            }
            a.NetPos += signed;
            if (a.NetPos == 0) a.AvgPrice = 0;
            var f = new FillEvent { Account = a.Name, ExecutionId = "X" + (++_exec), OrderId = orderId, Contract = contract, Action = action, Qty = qty, Price = price, Timestamp = DateTime.UtcNow };
            _fills.Add(f);
            Action<FillEvent> h = FillReceived;
            if (h != null) Task.Run(() => h(f));
        }

        /// <summary>A limit entry or a protective order gets filled (test / interop control).</summary>
        public void FillWorking(string account, string orderId, decimal price)
        {
            lock (_gate)
            {
                Acct a = Get(account);
                WorkingOrderInfo o = a.Orders.First(x => x.OrderId == orderId);
                FillLocked(a, o, price);
                if (!orderId.EndsWith("-E")) { foreach (var x in a.Orders) a.Done[x.OrderId] = "Cancelled"; a.Orders.Clear(); } // OCO sibling
            }
        }

        /// <summary>The user trades by hand in the Tradovate panel: an EXTERNAL fill the add-on did not cause.</summary>
        public void ExternalFill(string account, string action, int qty, decimal price)
        {
            lock (_gate) ApplyFill(Get(account), "manual-" + (_exec + 1), action, qty, price, Get(account).Contract);
        }

        public void SetPrice(decimal p) { LastPrice = p; }

        public async Task ModifyStopAsync(string account, string orderId, decimal stopPrice)
        {
            ModifyCalls++;
            await Gate();
            lock (_gate)
            {
                WorkingOrderInfo o = Get(account).Orders.FirstOrDefault(x => x.OrderId == orderId && x.OrderType == "Stop");
                if (o == null) throw new BrokerException("no working stop order " + orderId, false);
                o.StopPrice = stopPrice;
                if (ThrowAfterSubmitNext) { ThrowAfterSubmitNext = false; throw new InvalidOperationException("dropped after change"); }
            }
        }

        public async Task<int> CancelAllAsync(string account)
        {
            CancelAllCalls++;
            await Gate();
            lock (_gate)
            {
                Acct a = Get(account);
                // Entries go; protective orders of an open position stay (a flat account keeps nothing resting).
                int kept = 0;
                foreach (WorkingOrderInfo o in a.Orders.ToList())
                {
                    bool prot = o.OrderId.EndsWith("-S") || o.OrderId.EndsWith("-T");
                    if (prot && a.NetPos != 0) kept++; else a.Orders.Remove(o);
                }
                return kept;
            }
        }

        public async Task CancelOrderAsync(string account, string orderId)
        {
            await Gate();
            lock (_gate)
            {
                Acct a = Get(account);
                WorkingOrderInfo o = a.Orders.FirstOrDefault(x => x.OrderId == orderId);
                if (o == null) throw new BrokerException("order " + orderId + " not found", false);
                bool leftover = orderId.StartsWith("AR-") && (orderId.EndsWith("-S") || orderId.EndsWith("-T")) && a.NetPos == 0;
                if (!orderId.EndsWith("-E") && !leftover) throw new BrokerException("refusing to cancel protective order " + orderId + " (only an unfilled entry)", false);
                a.Orders.Remove(o);
                a.Done[orderId] = "Cancelled";
            }
        }

        public Task<OrderStatusInfo> OrderStatusAsync(string account, string clOrdId)
        {
            lock (_gate)
            {
                Acct a = Get(account);
                string e = "AR-" + clOrdId + "-E";
                Func<string, string> state = id =>
                {
                    if (a.Orders.Any(o => o.OrderId == id)) return "Working";
                    string d; return a.Done.TryGetValue(id, out d) ? d : null;
                };
                var r = new OrderStatusInfo { EntryState = state(e) };
                r.Found = r.EntryState != null;
                var fs = _fills.Where(f => f.Account == a.Name && f.OrderId == e).ToList();
                r.FilledQty = fs.Sum(f => f.Qty);
                if (r.FilledQty > 0) r.AvgPrice = fs.Sum(f => f.Price * f.Qty) / r.FilledQty;
                string s = "AR-" + clOrdId + "-S", t = "AR-" + clOrdId + "-T";
                r.StopState = state(s); if (r.StopState != null) r.StopId = s;
                r.TargetState = state(t); if (r.TargetState != null) r.TargetId = t;
                return Task.FromResult(r);
            }
        }

        /// <summary>NinjaTrader died after the target filled: the position is gone but the stop stays working (test control).</summary>
        public void TargetFilledStopLeft(string account, decimal price)
        {
            lock (_gate)
            {
                Acct a = Get(account);
                WorkingOrderInfo t = a.Orders.First(x => x.OrderId.EndsWith("-T"));
                a.Orders.Remove(t);
                a.Done[t.OrderId] = "Filled";
                ApplyFill(a, t.OrderId, t.Action, t.Qty, price, t.Contract);
            }
        }

        /// <summary>A working order the user placed by hand (not named AR-).</summary>
        public void AddManualOrder(string account, WorkingOrderInfo o) { lock (_gate) Get(account).Orders.Add(o); }

        public string LastFlattenContract;

        public async Task FlattenAsync(string account, string contract = null)
        {
            FlattenCalls++;
            LastFlattenContract = contract;
            await Gate();
            lock (_gate)
            {
                Acct a = Get(account);
                a.Orders.RemoveAll(o => contract == null || o.Contract == contract);
                if (a.NetPos != 0 && (contract == null || a.Contract == contract)) ApplyFill(a, "flat-" + (_exec + 1), a.NetPos > 0 ? "Sell" : "Buy", Math.Abs(a.NetPos), LastPrice, a.Contract);
                if (ThrowAfterSubmitNext) { ThrowAfterSubmitNext = false; throw new InvalidOperationException("dropped after flatten"); }
            }
        }

        public int NetPos(string account) { lock (_gate) return Get(account).NetPos; }
        public List<WorkingOrderInfo> Orders(string account) { lock (_gate) return Get(account).Orders.Select(Clone).ToList(); }
    }
}
