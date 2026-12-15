// =====================================================================================================================
// AnkhReflect: NinjaTrader 8 add-on (D194, phase A3), part 1 of 2: the order layer (NtBroker) and DPAPI settings.
// Part 2 (AddOnBase entry point, menu item, settings window) is AnkhReflectAddOn.cs. ALL protocol logic is in Core/*.cs.
//
// What it does: connects OUT to Paytience (wss://<app>/api/ankh/ws) and carries out the commands on the Tradovate
// account NinjaTrader is logged into, using only NinjaTrader's public NinjaScript Account API.
// Clean-room: written from NinjaTrader's public NinjaScript help guide and docs/ANKHREFLECT_SPEC.md. No CrossTrade code.
//
// *** THIS FILE COULD NOT BE COMPILED INSIDE NINJATRADER WHERE IT WAS WRITTEN. ***
// Every NinjaScript member whose exact name/signature must be confirmed in the NinjaScript Editor (F5 compile) carries
// a "VERIFY:" comment. See addon/AnkhReflect/README.md for the checklist.
//
// BRACKET APPROACH (the answer to "attached OCO or after the fill?"):
//   NinjaScript has no server-side parent/child bracket for a flat account: a Sell stop submitted before the long entry
//   fills would OPEN A SHORT. So the stop-loss and take-profit are created up front (so their ids are known and can be
//   returned to Paytience) but SUBMITTED ONLY AFTER THE ENTRY FILLS, as two orders sharing one OCO id (stop + target
//   cancel each other). Size = the filled quantity. If a protective order is rejected, the position is flattened at
//   once. The unprotected window is the few milliseconds between the entry fill and the protective Submit(); it is
//   covered by that rejected-then-flatten rule and by Paytience's own read-back (it never trusts an ack alone).
//   Order ids sent to Paytience are order NAMES "AR-<clOrdId>-E|S|T" (we set the Name), so they are known before
//   submission and are stable regardless of when NinjaTrader assigns OrderId. All orders use OrderEntry.Automated
//   (never disguised as manual, non-negotiable 4).
//
// INSTALL: copy Core/*.cs and NT8/*.cs into  Documents\NinjaTrader 8\bin\Custom\AddOns\AnkhReflect\  then
//   NinjaScript Editor -> F5. No extra references are needed since D237 (DPAPI is called through crypt32.dll P/Invoke, DpapiNative below).
// =====================================================================================================================
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices; // DPAPI by P/Invoke (crypt32.dll): no System.Security.dll reference needed (D237)
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using NinjaTrader.Cbi;
using NinjaTrader.Gui;
using NinjaTrader.Gui.Tools;
using NinjaTrader.NinjaScript;
using AnkhReflect.Core;

namespace NinjaTrader.NinjaScript.AddOns
{
    // -----------------------------------------------------------------------------------------------------------------
    // Windows DPAPI (current user) through crypt32.dll. Same blob format as System.Security.Cryptography.ProtectedData with
    // DataProtectionScope.CurrentUser (flags CRYPTPROTECT_UI_FORBIDDEN, no LOCAL_MACHINE), so no System.Security.dll reference is
    // needed in the NinjaScript editor. VERIFY on PC: a secret written by the PowerShell installer (ProtectedData) is read back here.
    // -----------------------------------------------------------------------------------------------------------------
    static class DpapiNative
    {
        [StructLayout(LayoutKind.Sequential)]
        struct DATA_BLOB { public int cbData; public IntPtr pbData; }

        [DllImport("crypt32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
        static extern bool CryptProtectData(ref DATA_BLOB pDataIn, string szDataDescr, ref DATA_BLOB pOptionalEntropy, IntPtr pvReserved, IntPtr pPromptStruct, int dwFlags, out DATA_BLOB pDataOut);
        [DllImport("crypt32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
        static extern bool CryptUnprotectData(ref DATA_BLOB pDataIn, IntPtr ppszDataDescr, ref DATA_BLOB pOptionalEntropy, IntPtr pvReserved, IntPtr pPromptStruct, int dwFlags, out DATA_BLOB pDataOut);
        [DllImport("kernel32.dll")] static extern IntPtr LocalFree(IntPtr h);

        const int UI_FORBIDDEN = 0x1;

        static DATA_BLOB ToBlob(byte[] b, out IntPtr mem)
        {
            mem = Marshal.AllocHGlobal(b.Length == 0 ? 1 : b.Length);
            if (b.Length > 0) Marshal.Copy(b, 0, mem, b.Length);
            return new DATA_BLOB { cbData = b.Length, pbData = mem };
        }

        static byte[] Run(bool protect, byte[] data, byte[] entropy)
        {
            IntPtr m1 = IntPtr.Zero, m2 = IntPtr.Zero; DATA_BLOB outb = new DATA_BLOB();
            try
            {
                DATA_BLOB i = ToBlob(data, out m1), e = ToBlob(entropy, out m2);
                bool ok = protect ? CryptProtectData(ref i, "AnkhReflect", ref e, IntPtr.Zero, IntPtr.Zero, UI_FORBIDDEN, out outb)
                                  : CryptUnprotectData(ref i, IntPtr.Zero, ref e, IntPtr.Zero, IntPtr.Zero, UI_FORBIDDEN, out outb);
                if (!ok) throw new InvalidOperationException("DPAPI call failed (Win32 error " + Marshal.GetLastWin32Error() + ")");
                byte[] res = new byte[outb.cbData];
                Marshal.Copy(outb.pbData, res, 0, outb.cbData);
                return res;
            }
            finally
            {
                if (outb.pbData != IntPtr.Zero) LocalFree(outb.pbData);
                if (m1 != IntPtr.Zero) Marshal.FreeHGlobal(m1);
                if (m2 != IntPtr.Zero) Marshal.FreeHGlobal(m2);
            }
        }

        public static byte[] Protect(byte[] data, byte[] entropy) { return Run(true, data, entropy); }
        public static byte[] Unprotect(byte[] data, byte[] entropy) { return Run(false, data, entropy); }
    }

    // -----------------------------------------------------------------------------------------------------------------
    // Settings: server URL, on/off, pairing secret. The secret is stored ONLY encrypted with Windows DPAPI
    // (current Windows user), never as plain text, never logged.
    // -----------------------------------------------------------------------------------------------------------------
    public sealed class AnkhSettings
    {
        public string ServerUrl = "";
        public bool Enabled;
        public string SecretProtected = ""; // base64(DPAPI(secret))
        // Audit #5 safety limits. Empty list / 0 = off = today's behaviour.
        public List<string> AllowedAccounts = new List<string>();
        public int MaxOrdersPerAccountPerDay;
        // Installer option: run the Sim self-test once per NEW add-on version (Sim accounts only). Default off.
        public bool AutoSelfTestOnStart;
        public string SelfTestedVersion = "";

        public SafetyLimits Limits()
        {
            return new SafetyLimits { AllowedAccounts = AllowedAccounts, MaxOrdersPerAccountPerDay = MaxOrdersPerAccountPerDay };
        }

        public static string Dir
        {
            // VERIFY on PC: NinjaTrader.Core.Globals.UserDataDir = Documents\NinjaTrader 8\
            get { return Path.Combine(NinjaTrader.Core.Globals.UserDataDir, "AnkhReflect"); }
        }
        static string FilePath { get { return Path.Combine(Dir, "settings.json"); } }

        public static AnkhSettings Load()
        {
            var s = new AnkhSettings();
            try
            {
                if (!File.Exists(FilePath)) return s;
                SettingsData d = SettingsFile.Parse(File.ReadAllText(FilePath, Encoding.UTF8)); // unreadable file = defaults (disabled)
                s.ServerUrl = d.ServerUrl; s.Enabled = d.Enabled; s.SecretProtected = d.SecretProtected;
                s.AllowedAccounts = d.AllowedAccounts; s.MaxOrdersPerAccountPerDay = d.MaxOrdersPerAccountPerDay;
                s.AutoSelfTestOnStart = d.AutoSelfTestOnStart; s.SelfTestedVersion = d.SelfTestedVersion;
            }
            catch (Exception) { }
            return s;
        }

        public void Save()
        {
            Directory.CreateDirectory(Dir);
            string json = SettingsFile.ToJson(new SettingsData
            {
                ServerUrl = ServerUrl, Enabled = Enabled, SecretProtected = SecretProtected, AllowedAccounts = AllowedAccounts,
                MaxOrdersPerAccountPerDay = MaxOrdersPerAccountPerDay, AutoSelfTestOnStart = AutoSelfTestOnStart, SelfTestedVersion = SelfTestedVersion,
            });
            File.WriteAllText(FilePath, json, Encoding.UTF8);
        }

        public bool HasSecret { get { return !string.IsNullOrEmpty(SecretProtected); } }

        public void SetSecret(string plain)
        {
            SecretProtected = SettingsFile.ProtectSecret(plain, (d, e) => DpapiNative.Protect(d, e));
        }

        /// <summary>Decrypts the secret in memory only. Returns null if it cannot be decrypted (other Windows user / profile).</summary>
        public string GetSecret()
        {
            if (!HasSecret) return null;
            try { return SettingsFile.UnprotectSecret(SecretProtected, (d, e) => DpapiNative.Unprotect(d, e)); }
            catch (Exception) { return null; }
        }
    }

    // -----------------------------------------------------------------------------------------------------------------
    // The IBroker implementation on the public NinjaScript Account API.
    // -----------------------------------------------------------------------------------------------------------------
    public sealed class NtBroker : IBroker
    {
        sealed class Bracket
        {
            public string ClOrdId;
            public Account Account;
            public Instrument Instrument;
            public Order Entry, Stop, Target;
            public int Qty;
            public double StopPrice, TargetPrice;
            public bool EntryBuy;
            public bool ProtectiveSent;
            public bool Closed;          // position gone / bracket cancelled: never submit protective orders for it again
            public int ProtectedQty;     // quantity the OCO pair currently covers
            public readonly SemaphoreSlim Gate = new SemaphoreSlim(1, 1); // serialises protect/resize work
            public TaskCompletionSource<string> Outcome = new TaskCompletionSource<string>(); // null = protective orders submitted
        }

        readonly object _gate = new object();
        const int MaxSessionFills = 2000; // bounded history list (chunked to the app 200 per frame)
        readonly List<FillEvent> _fills = new List<FillEvent>();
        readonly HashSet<string> _seenExec = new HashSet<string>();
        readonly HashSet<string> _attached = new HashSet<string>();
        readonly Dictionary<string, Bracket> _brackets = new Dictionary<string, Bracket>();
        readonly Dictionary<string, DateTime> _lastPnlPush = new Dictionary<string, DateTime>();
        readonly Action<string> _log;

        public event Action<FillEvent> FillReceived;
        public event Action<PnlEvent> PnlUpdated;

        public NtBroker(Action<string> log) { _log = log; AttachAccounts(); }

        // ---------- accounts ----------
        List<Account> Accounts()
        {
            var l = new List<Account>();
            lock (Account.All) { foreach (Account a in Account.All) l.Add(a); } // VERIFY: Account.All is a lockable collection
            return l;
        }

        Account Find(string name)
        {
            foreach (Account a in Accounts()) if (string.Equals(a.Name, name, StringComparison.OrdinalIgnoreCase)) return a;
            throw new BrokerException("account " + name + " is not in NinjaTrader (log in to the Tradovate connection first)", false);
        }

        static bool IsUp(Account a)
        {
            // VERIFY: Account.Connection.Status == ConnectionStatus.Connected
            return a.Connection != null && a.Connection.Status == ConnectionStatus.Connected;
        }

        Account FindUp(string name)
        {
            Account a = Find(name);
            if (!IsUp(a)) throw new BrokerException("NinjaTrader connection for " + name + " is not connected", false);
            return a;
        }

        /// <summary>Subscribes (once per account) to order and execution events. Called at start and on every P&amp;L tick, so
        /// accounts that appear later (connection comes up after NinjaTrader starts) are picked up.</summary>
        void AttachAccounts()
        {
            foreach (Account a in Accounts())
            {
                lock (_gate) { if (!_attached.Add(a.Name)) continue; }
                a.ExecutionUpdate += OnExecutionUpdate;     // VERIFY: Account.ExecutionUpdate(object, ExecutionEventArgs)
                a.OrderUpdate += OnOrderUpdate;             // VERIFY: Account.OrderUpdate(object, OrderEventArgs)
                a.AccountItemUpdate += OnAccountItemUpdate; // VERIFY: Account.AccountItemUpdate(object, AccountItemEventArgs)
                BackfillExecutions(a);
            }
        }

        public IReadOnlyList<string> AccountNames()
        {
            AttachAccounts();
            return Accounts().Select(a => a.Name).ToList();
        }

        public BrokerStatus Status()
        {
            var s = new BrokerStatus();
            foreach (Account a in Accounts()) { s.Accounts.Add(a.Name); if (IsUp(a)) s.Connected = true; }
            return s;
        }

        // ---------- ids ----------
        static string IdOf(Order o)
        {
            // Our orders are found by NAME so the id is known before NinjaTrader assigns OrderId.
            return o.Name != null && o.Name.StartsWith("AR-", StringComparison.Ordinal) ? o.Name : o.OrderId;
        }

        static bool IsLive(Order o)
        {
            // VERIFY: OrderState members
            switch (o.OrderState)
            {
                case OrderState.Accepted: case OrderState.Working: case OrderState.PartFilled: case OrderState.Submitted:
                case OrderState.TriggerPending: case OrderState.ChangePending: case OrderState.ChangeSubmitted:
                    return true;
                default: return false;
            }
        }

        static bool IsStopType(Order o) { return o.OrderType == OrderType.StopMarket || o.OrderType == OrderType.StopLimit; }

        List<Order> LiveOrders(Account a)
        {
            var l = new List<Order>();
            lock (a.Orders) { foreach (Order o in a.Orders) if (IsLive(o)) l.Add(o); } // VERIFY: Account.Orders is lockable
            return l;
        }

        Order FindLive(Account a, string id)
        {
            foreach (Order o in LiveOrders(a)) if (IdOf(o) == id) return o;
            return null;
        }

        static int NetPos(Account a, Instrument inst)
        {
            lock (a.Positions)
            {
                foreach (Position p in a.Positions)
                    if (p.Instrument == inst && p.MarketPosition != MarketPosition.Flat)
                        return p.MarketPosition == MarketPosition.Long ? p.Quantity : -p.Quantity;
            }
            return 0;
        }

        static string ActionName(OrderAction act)
        {
            return act == OrderAction.Buy || act == OrderAction.BuyToCover ? "Buy" : "Sell";
        }

        // ---------- reads ----------
        static decimal? Money(Account a, AccountItem item)
        {
            double v = a.Get(item, Currency.UsDollar); // VERIFY: Account.Get(AccountItem, Currency)
            if (double.IsNaN(v) || double.IsInfinity(v) || v == double.MaxValue || v == double.MinValue) return null;
            return Math.Round((decimal)v, 2);
        }

        static bool IsSimAccount(Account a)
        {
            try { return a.Provider == Provider.Simulator || a.Provider == Provider.Playback || string.Equals(a.Name, "Backtest", StringComparison.OrdinalIgnoreCase); }
            catch (Exception) { return false; }
        }

        public Task<IReadOnlyList<AccountSnapshot>> SnapshotAsync()
        {
            AttachAccounts();
            var list = new List<AccountSnapshot>();
            foreach (Account a in Accounts())
            {
                var s = new AccountSnapshot { Name = a.Name, IsSimulated = IsSimAccount(a) };
                if (!IsUp(a)) { s.Error = "NinjaTrader connection not connected"; s.Disconnected = true; list.Add(s); continue; }
                s.NetLiq = Money(a, AccountItem.NetLiquidation);
                s.OpenPnl = Money(a, AccountItem.UnrealizedProfitLoss); // VERIFY: AccountItem.UnrealizedProfitLoss; NetLiquidation includes it
                lock (a.Positions)
                {
                    foreach (Position p in a.Positions)
                    {
                        if (p.MarketPosition == MarketPosition.Flat) continue;
                        s.Positions.Add(new PositionInfo
                        {
                            Symbol = p.Instrument.MasterInstrument.Name, Contract = p.Instrument.FullName,
                            NetPos = p.MarketPosition == MarketPosition.Long ? p.Quantity : -p.Quantity,
                            NetPrice = (decimal)p.AveragePrice,
                        });
                    }
                }
                foreach (Order o in LiveOrders(a))
                {
                    var w = new WorkingOrderInfo
                    {
                        OrderId = IdOf(o), Contract = o.Instrument.FullName, Action = ActionName(o.OrderAction), Qty = o.Quantity,
                        OrderType = IsStopType(o) ? "Stop" : o.OrderType == OrderType.Market ? "Market" : "Limit",
                    };
                    if (IsStopType(o)) w.StopPrice = (decimal)o.StopPrice;
                    if (o.OrderType == OrderType.Limit || o.OrderType == OrderType.StopLimit) w.Price = (decimal)o.LimitPrice;
                    s.WorkingOrders.Add(w);
                }
                list.Add(s);
            }
            return Task.FromResult<IReadOnlyList<AccountSnapshot>>(list);
        }

        public IReadOnlyList<PnlEvent> PnlSnapshot()
        {
            AttachAccounts();
            var l = new List<PnlEvent>();
            foreach (Account a in Accounts())
            {
                if (!IsUp(a)) continue; // no event rather than a made-up number: Paytience's pnl_age watchdog then trips
                l.Add(new PnlEvent { Account = a.Name, NetLiq = Money(a, AccountItem.NetLiquidation), OpenPnl = Money(a, AccountItem.UnrealizedProfitLoss), Timestamp = DateTime.UtcNow });
            }
            return l;
        }

        // ---------- helpers for the self-test ----------
        /// <summary>OCO id of a working order (null if unknown). VERIFY: Order.Oco</summary>
        public string OcoOf(string account, string orderId)
        {
            Order o = FindLive(Find(account), orderId);
            return o == null ? null : o.Oco;
        }

        /// <summary>Last traded price of an instrument, or null without market data. VERIFY: Instrument.MarketData.Last.Price
        /// (needs a connected data feed; the self-test window also accepts a typed reference price).</summary>
        readonly object _mdGate = new object();
        readonly Dictionary<string, NinjaTrader.Data.MarketData> _md = new Dictionary<string, NinjaTrader.Data.MarketData>();
        readonly Dictionary<string, double> _mdLast = new Dictionary<string, double>();

        /// <summary>Last traded price, or null without market data. Instrument.MarketData is often empty for an instrument no chart
        /// has open, so the first call also subscribes (NinjaScript AddOn pattern: new MarketData(instrument) + Update) and later
        /// calls read the last price it pushed. VERIFY on PC: Simulated Data Feed and Playback both push Last through Update.</summary>
        public decimal? LastPrice(string contract)
        {
            try
            {
                Instrument inst = Instrument.GetInstrument(contract);
                if (inst == null) return null;
                if (inst.MarketData != null && inst.MarketData.Last != null && inst.MarketData.Last.Price > 0)
                    return Math.Round((decimal)inst.MarketData.Last.Price, 4);
                lock (_mdGate)
                {
                    if (!_md.ContainsKey(contract))
                    {
                        var md = new NinjaTrader.Data.MarketData(inst);
                        md.Update += OnMarketData;
                        _md[contract] = md;
                    }
                    double p;
                    if (_mdLast.TryGetValue(contract, out p) && p > 0) return Math.Round((decimal)p, 4);
                }
                return null;
            }
            catch (Exception) { return null; }
        }

        void OnMarketData(object sender, NinjaTrader.Data.MarketDataEventArgs e)
        {
            if (e == null || e.MarketDataType != NinjaTrader.Data.MarketDataType.Last || e.Price <= 0) return;
            lock (_mdGate) foreach (var kv in _md) if (ReferenceEquals(kv.Value, sender)) { _mdLast[kv.Key] = e.Price; break; }
        }

        /// <summary>Unsubscribe the market data LastPrice started (on stop / after the self-test), as the AddOn docs do.</summary>
        public void ReleaseMarketData()
        {
            lock (_mdGate)
            {
                foreach (var md in _md.Values) { try { md.Update -= OnMarketData; } catch (Exception) { } }
                _md.Clear(); _mdLast.Clear();
            }
        }

        public IReadOnlyList<FillEvent> SessionFills() { lock (_gate) return _fills.ToList(); }

        // ---------- writes ----------
        public async Task<BracketResult> PlaceBracketAsync(PlaceBracketRequest r)
        {
            Account a = FindUp(r.Account);
            Instrument inst = Instrument.GetInstrument(r.Contract); // VERIFY: Instrument.GetInstrument("MNQ 12-26") (null if unknown)
            if (inst == null) throw new BrokerException("instrument " + r.Contract + " unknown to NinjaTrader", false);
            string cl = new string(r.ClOrdId.Where(c => char.IsLetterOrDigit(c) || c == '_' || c == '-').ToArray());
            if (cl.Length == 0) throw new BrokerException("bad clOrdId", false);
            string e = "AR-" + cl + "-E", s = "AR-" + cl + "-S", t = "AR-" + cl + "-T";

            bool buy = r.Action == "buy";
            // Hedge / reversal guard on top of Paytience's own rules (BracketGuard, D196): one position per account unless
            // Paytience marks a same-direction add-on; never beside an opposite position or entry.
            var working = new List<KeyValuePair<string, string>>();
            foreach (Order w in LiveOrders(a)) if (w.Instrument == inst) working.Add(new KeyValuePair<string, string>(IdOf(w), ActionName(w.OrderAction)));
            string why = BracketGuard.Check(r.AddOn, buy, NetPos(a, inst), working);
            if (why != null) throw new BrokerException("account " + r.Account + " " + why + " (" + r.Contract + ")", false);

            Bracket b;
            lock (_gate)
            {
                if (_brackets.ContainsKey(cl)) throw new BrokerException("duplicate clOrdId " + cl + ": refusing to place twice", false);
                // D244: durable check. The in-memory map is empty after a NinjaTrader / add-on restart; the account's own
                // orders and today's executions still carry the name, so a replay after a restart is refused too.
                if (KnownToday(a, e)) throw new BrokerException("duplicate clOrdId " + cl + ": " + e + " already exists in the account today; refusing to place twice", false);
                b = new Bracket { ClOrdId = cl, Account = a, Instrument = inst, Qty = r.Qty, EntryBuy = buy };
                _brackets[cl] = b;
            }

            double stopPx = inst.MasterInstrument.RoundToTickSize((double)r.StopLoss);   // VERIFY: MasterInstrument.RoundToTickSize
            double tpPx = inst.MasterInstrument.RoundToTickSize((double)r.TakeProfit);
            double limPx = r.LimitPrice.HasValue ? inst.MasterInstrument.RoundToTickSize((double)r.LimitPrice.Value) : 0;
            try
            {
                // VERIFY signature: Account.CreateOrder(Instrument, OrderAction, OrderType, OrderEntry, TimeInForce, int quantity,
                //   double limitPrice, double stopPrice, string oco, string name, DateTime gtd, CustomOrder customOrder)
                // (older 8.0.x builds have no OrderEntry argument: remove it there.)
                // A short is OPENED with SellShort; plain Sell only closes a long. VERIFY: OrderAction.SellShort / BuyToCover.
                b.Entry = a.CreateOrder(inst, buy ? OrderAction.Buy : OrderAction.SellShort,
                    r.OrderType == "limit" ? OrderType.Limit : OrderType.Market, OrderEntry.Automated, TimeInForce.Day,
                    r.Qty, limPx, 0, string.Empty, e, NinjaTrader.Core.Globals.MaxDate, null);
                CreateProtective(b, r.Qty, buy, stopPx, tpPx, s, t);
            }
            catch (Exception ex)
            {
                Forget(cl);
                throw new BrokerException("could not build the orders: " + ex.Message, false); // nothing submitted yet
            }
            b.StopPrice = stopPx; b.TargetPrice = tpPx;

            try { a.Submit(new[] { b.Entry }); } // VERIFY: Account.Submit(IEnumerable<Order>)
            catch (Exception ex)
            {
                // The submit call itself failed: the order may or may not have left. Say so; Paytience reconciles.
                throw new BrokerException("submit failed (" + ex.Message + "); outcome unknown", true);
            }

            if (r.OrderType == "market")
            {
                // Wait a little for the fill + protective submit so the ack means "protected" in the normal case.
                Task done = await Task.WhenAny(b.Outcome.Task, Task.Delay(3000)).ConfigureAwait(false);
                if (done == b.Outcome.Task && b.Outcome.Task.Result != null)
                    throw new BrokerException(b.Outcome.Task.Result, b.Outcome.Task.Result.StartsWith("UNKNOWN:", StringComparison.Ordinal));
                // timeout: still working; the order handler carries on. Paytience verifies by snapshot.
            }
            return new BracketResult { OrderId = e, StopId = s, TpId = t };
        }

        void CreateProtective(Bracket b, int qty, bool entryBuy, double stopPx, double tpPx, string stopName, string tpName)
        {
            string oco = "AR-" + b.ClOrdId + "-" + Guid.NewGuid().ToString("N").Substring(0, 8); // one OCO id per bracket
            OrderAction exit = entryBuy ? OrderAction.Sell : OrderAction.BuyToCover;
            // The exit action must match the position side: a long closes with Sell, a short closes with BuyToCover.
            // VERIFY: OrderAction.BuyToCover / SellShort naming in the NinjaScript docs.
            b.Stop = b.Account.CreateOrder(b.Instrument, exit, OrderType.StopMarket, OrderEntry.Automated, TimeInForce.Gtc, qty, 0, stopPx, oco, stopName, NinjaTrader.Core.Globals.MaxDate, null);
            b.Target = b.Account.CreateOrder(b.Instrument, exit, OrderType.Limit, OrderEntry.Automated, TimeInForce.Gtc, qty, tpPx, 0, oco, tpName, NinjaTrader.Core.Globals.MaxDate, null);
        }

        /// <summary>True when the account has an order (any state) or an execution today named <paramref name="name"/>.
        /// A read error counts as "known": refusing a place is safe, placing twice is not.</summary>
        bool KnownToday(Account a, string name)
        {
            try
            {
                lock (a.Orders) { foreach (Order o in a.Orders) if (o.Name == name) return true; }
                DateTime today = DateTime.Now.Date;
                lock (a.Executions) // VERIFY: Account.Executions holds the session's executions; Execution.Time is local
                {
                    foreach (Execution x in a.Executions)
                        if (x.Order != null && x.Order.Name == name && x.Time.Date == today) return true;
                }
                return false;
            }
            catch (Exception ex)
            {
                _log("duplicate check could not read orders/executions: " + ex.Message);
                throw new BrokerException("could not check for a duplicate order (" + ex.Message + "); nothing was sent", false);
            }
        }

        /// <summary>Read-only: state of AR-&lt;cl&gt;-E/-S/-T from the account's order and execution collections.</summary>
        public Task<OrderStatusInfo> OrderStatusAsync(string account, string clOrdId)
        {
            Account a = Find(account);
            string cl = new string(clOrdId.Where(c => char.IsLetterOrDigit(c) || c == '_' || c == '-').ToArray());
            string e = "AR-" + cl + "-E", s = "AR-" + cl + "-S", t = "AR-" + cl + "-T";
            var r = new OrderStatusInfo();
            Order entry = null, stop = null, target = null;
            lock (a.Orders)
            {
                foreach (Order o in a.Orders) // the last order of a name wins (NinjaTrader keeps one per name per bracket)
                {
                    if (o.Name == e) entry = o; else if (o.Name == s) stop = o; else if (o.Name == t) target = o;
                }
            }
            if (entry != null)
            {
                r.Found = true; r.EntryState = entry.OrderState.ToString(); r.FilledQty = entry.Filled; // VERIFY: Order.Filled
                if (entry.Filled > 0) r.AvgPrice = Math.Round((decimal)entry.AverageFillPrice, 4); // VERIFY: Order.AverageFillPrice
            }
            if (stop != null) { r.StopId = s; r.StopState = stop.OrderState.ToString(); }
            if (target != null) { r.TargetId = t; r.TargetState = target.OrderState.ToString(); }
            return Task.FromResult(r);
        }

        void Forget(string cl) { lock (_gate) _brackets.Remove(cl); }

        public async Task ModifyStopAsync(string account, string orderId, decimal stopPrice)
        {
            Account a = FindUp(account);
            Order o = FindLive(a, orderId);
            if (o == null || !IsStopType(o)) throw new BrokerException("no working stop order " + orderId, false);
            double px = o.Instrument.MasterInstrument.RoundToTickSize((double)stopPrice);
            try
            {
                o.StopPriceChanged = px;      // VERIFY: Order.StopPriceChanged then Account.Change(...) is the documented way
                a.Change(new[] { o });        // VERIFY: Account.Change(IEnumerable<Order>)
            }
            catch (Exception ex) { throw new BrokerException("change failed (" + ex.Message + "); outcome unknown", true); }
            await Task.Yield(); // command ack only; Paytience confirms with a snapshot
        }

        /// <summary>Cancels unfilled ENTRY orders only. Protective orders (-S/-T, stops, anything reducing the position) of an
        /// open position stay working; returns how many were kept. With NO position on an instrument, leftover protective
        /// orders are cancelled (never leave a resting GTC stop on a flat account).</summary>
        public async Task<int> CancelAllAsync(string account)
        {
            Account a = FindUp(account);
            var cancel = new List<Order>();
            int kept = 0;
            foreach (Order o in LiveOrders(a))
            {
                if (IsProtective(a, o) && NetPos(a, o.Instrument) != 0) { kept++; continue; }
                cancel.Add(o);
            }
            foreach (Order o in cancel) CloseBracketOf(o);
            if (cancel.Count > 0)
            {
                try { a.Cancel(cancel); } // VERIFY: Account.Cancel(IEnumerable<Order>)
                catch (Exception ex) { throw new BrokerException("cancel failed (" + ex.Message + "); outcome unknown", true); }
            }
            await Task.Yield();
            return kept;
        }

        bool IsProtective(Account a, Order o)
        {
            return (o.Name != null && (o.Name.EndsWith("-S", StringComparison.Ordinal) || o.Name.EndsWith("-T", StringComparison.Ordinal)))
                || IsStopType(o)
                || (NetPos(a, o.Instrument) > 0 && ActionName(o.OrderAction) == "Sell")
                || (NetPos(a, o.Instrument) < 0 && ActionName(o.OrderAction) == "Buy");
        }

        /// <summary>An order is being cancelled by command: its bracket must not later submit protective orders for an
        /// entry that never filled. A partly filled entry keeps its bracket open (the cancel-with-fills path protects it).</summary>
        void CloseBracketOf(Order o)
        {
            if (o.Name == null || !o.Name.StartsWith("AR-", StringComparison.Ordinal) || o.Name.Length < 5) return;
            string cl = o.Name.Substring(3, o.Name.Length - 5);
            lock (_gate)
            {
                Bracket b;
                if (!_brackets.TryGetValue(cl, out b)) return;
                if (o.Name.EndsWith("-E", StringComparison.Ordinal) && o.Filled > 0) return; // VERIFY: Order.Filled
                if (o.Name.EndsWith("-E", StringComparison.Ordinal)) b.Closed = true;
            }
        }

        public async Task CancelOrderAsync(string account, string orderId)
        {
            Account a = FindUp(account);
            Order o = FindLive(a, orderId);
            if (o == null) throw new BrokerException("order " + orderId + " not found or not working", false);
            // Only an unfilled ENTRY may be cancelled by itself. Protective orders (our -S/-T, any stop, or any order that
            // reduces the open position) are refused: cancelling them would leave a position naked.
            // D244: the one exception is a LEFTOVER AR-…-S/-T on an instrument the account is FLAT in (NinjaTrader's OCO lives
            // on the PC; if it died after the target filled, the stop can stay working at the broker). Nothing is naked then.
            bool leftover = o.Name != null && o.Name.StartsWith("AR-", StringComparison.Ordinal)
                && (o.Name.EndsWith("-S", StringComparison.Ordinal) || o.Name.EndsWith("-T", StringComparison.Ordinal))
                && NetPos(a, o.Instrument) == 0;
            if (IsProtective(a, o) && !leftover) throw new BrokerException("refusing to cancel protective order " + orderId + " (only an unfilled entry, or a leftover on a flat account)", false);
            try { a.Cancel(new[] { o }); }
            catch (Exception ex) { throw new BrokerException("cancel failed (" + ex.Message + "); outcome unknown", true); }
            CloseBracketOf(o); // only once the cancel went out: a failed cancel leaves the bracket able to protect a late fill
            await Task.Yield();
        }

        public async Task FlattenAsync(string account, string contract = null)
        {
            Account a = FindUp(account);
            Func<Instrument, bool> mine = i => contract == null || i.FullName == contract;
            var insts = new List<Instrument>();
            lock (a.Positions) { foreach (Position p in a.Positions) if (p.MarketPosition != MarketPosition.Flat && mine(p.Instrument)) insts.Add(p.Instrument); }
            foreach (Order o in LiveOrders(a)) if (mine(o.Instrument) && !insts.Contains(o.Instrument)) insts.Add(o.Instrument);
            lock (_gate) { foreach (Bracket bk in _brackets.Values) if (bk.Account == a && mine(bk.Instrument)) bk.Closed = true; } // nothing may be re-protected after this
            if (insts.Count == 0) return; // already flat, nothing working
            try { a.Flatten(insts); } // VERIFY: Account.Flatten(ICollection<Instrument>) closes positions and cancels working orders
            catch (Exception ex) { throw new BrokerException("flatten failed (" + ex.Message + "); outcome unknown", true); }
            // NinjaTrader's own Flatten can time out ("Close operation failed"). Confirm flat; else cancel and close with market orders.
            if (await FlatWithin(a, insts, 6000)) return;
            _log("Flatten not confirmed: cancelling orders and closing with market orders on " + a.Name);
            try { List<Order> live = LiveOrders(a).Where(o => mine(o.Instrument)).ToList(); if (live.Count > 0) a.Cancel(live); } catch (Exception ex) { _log("fallback cancel: " + ex.Message); }
            foreach (Instrument i in insts)
            {
                int n = NetPos(a, i);
                if (n == 0) continue;
                Order mkt = a.CreateOrder(i, n > 0 ? OrderAction.Sell : OrderAction.BuyToCover, OrderType.Market, OrderEntry.Automated, TimeInForce.Day, Math.Abs(n), 0, 0, string.Empty, "AR-flatten", NinjaTrader.Core.Globals.MaxDate, null);
                a.Submit(new[] { mkt });
            }
            if (!await FlatWithin(a, insts, 6000)) throw new BrokerException("flatten not confirmed after market close; outcome unknown", true);
            await Task.Yield();
        }

        async Task<bool> FlatWithin(Account a, List<Instrument> insts, int ms)
        {
            for (int t = 0; t < ms; t += 100)
            {
                bool flat = true;
                foreach (Instrument i in insts) if (NetPos(a, i) != 0) flat = false;
                if (flat && LiveOrders(a).Count(o => insts.Contains(o.Instrument)) == 0) return true;
                await Task.Delay(100);
            }
            return false;
        }

        // ---------- events ----------
        void BackfillExecutions(Account a)
        {
            try
            {
                lock (a.Executions) // VERIFY: Account.Executions
                {
                    foreach (Execution x in a.Executions) Record(a.Name, x.ExecutionId, x.Order, x.Instrument, x.Price, x.Quantity, x.Time, false);
                }
            }
            catch (Exception ex) { _log("Could not read earlier executions: " + ex.Message); }
        }

        void OnExecutionUpdate(object sender, ExecutionEventArgs e)
        {
            try
            {
                Account a = sender as Account;
                if (a == null || e.Execution == null) return;
                // VERIFY: e.ExecutionId / e.Price / e.Quantity / e.Time exist on ExecutionEventArgs (else use e.Execution.*)
                Record(a.Name, e.ExecutionId, e.Execution.Order, e.Execution.Instrument, e.Price, e.Quantity, e.Time, true);
            }
            catch (Exception ex) { _log("ExecutionUpdate error: " + ex.Message); }
        }

        void Record(string account, string execId, Order order, Instrument inst, double price, int qty, DateTime time, bool raise)
        {
            if (string.IsNullOrEmpty(execId) || order == null || qty <= 0) return;
            DateTime utc = time.Kind == DateTimeKind.Utc ? time : DateTime.SpecifyKind(time, DateTimeKind.Local).ToUniversalTime(); // VERIFY: NT times are local
            var f = new FillEvent
            {
                Account = account, ExecutionId = execId, OrderId = IdOf(order), Contract = inst.FullName,
                Action = ActionName(order.OrderAction), Qty = qty, Price = (decimal)price, Timestamp = utc,
            };
            lock (_gate)
            {
                if (!_seenExec.Add(execId)) return;
                // History replays only the current session (bounded): fills older than 24 h are dropped and at most
                // the newest MaxSessionFills are kept. _seenExec still dedups them.
                _fills.Add(f);
                DateTime cutoff = DateTime.UtcNow.AddHours(-24);
                _fills.RemoveAll(x => x.Timestamp < cutoff);
                if (_fills.Count > MaxSessionFills) _fills.RemoveRange(0, _fills.Count - MaxSessionFills);
            }
            if (!raise) return;
            Action<FillEvent> h = FillReceived;
            if (h != null) h(f);
        }

        void OnAccountItemUpdate(object sender, AccountItemEventArgs e)
        {
            try
            {
                Account a = sender as Account;
                if (a == null || (e.AccountItem != AccountItem.NetLiquidation && e.AccountItem != AccountItem.UnrealizedProfitLoss)) return;
                lock (_gate)
                {
                    DateTime last;
                    if (_lastPnlPush.TryGetValue(a.Name, out last) && (DateTime.UtcNow - last).TotalMilliseconds < 1000) return; // 1 push/s/account
                    _lastPnlPush[a.Name] = DateTime.UtcNow;
                }
                Action<PnlEvent> h = PnlUpdated;
                if (h != null) h(new PnlEvent { Account = a.Name, NetLiq = Money(a, AccountItem.NetLiquidation), OpenPnl = Money(a, AccountItem.UnrealizedProfitLoss), Timestamp = DateTime.UtcNow });
            }
            catch (Exception ex) { _log("AccountItemUpdate error: " + ex.Message); }
        }

        /// <summary>Protective orders are submitted ONLY here, once the entry has filled. See the header comment.</summary>
        void OnOrderUpdate(object sender, OrderEventArgs e)
        {
            try
            {
                Order o = e.Order;
                if (o == null || o.Name == null || !o.Name.StartsWith("AR-", StringComparison.Ordinal)) return;
                string role = o.Name.Substring(o.Name.Length - 1);
                string cl = o.Name.Substring(3, o.Name.Length - 5);
                Bracket b;
                lock (_gate) { if (!_brackets.TryGetValue(cl, out b)) return; }

                if (role == "E")
                {
                    // Cumulative filled quantity is protected at once, also on PartFilled (later fills resize the pair).
                    if (e.OrderState == OrderState.PartFilled) ProtectAsync(b, e.Filled);
                    else if (e.OrderState == OrderState.Filled) ProtectAsync(b, o.Quantity);
                    else if (e.OrderState == OrderState.Cancelled && e.Filled > 0) ProtectAsync(b, e.Filled); // remainder cancelled: protect what filled
                    else if (e.OrderState == OrderState.Rejected || (e.OrderState == OrderState.Cancelled && e.Filled == 0))
                    {
                        b.Outcome.TrySetResult("entry " + e.OrderState + " (" + e.Error + ")"); // VERIFY: OrderEventArgs.Error
                        lock (_gate) { b.Closed = true; }
                        Forget(cl);
                    }
                }
                else if (e.OrderState == OrderState.Rejected)
                {
                    _log("PROTECTIVE ORDER REJECTED on " + b.Account.Name + " (" + o.Name + "): flattening");
                    EmergencyFlatten(b);
                    b.Outcome.TrySetResult("UNKNOWN: protective order rejected, account flattened; reconcile");
                }
            }
            catch (Exception ex) { _log("OrderUpdate error: " + ex.Message); }
        }

        /// <summary>Protect (or enlarge protection to) qty contracts. Runs off the NinjaTrader event thread and one at a time per bracket.</summary>
        void ProtectAsync(Bracket b, int qty)
        {
            Task.Run(async () =>
            {
                await b.Gate.WaitAsync().ConfigureAwait(false);
                try { await ProtectLocked(b, qty).ConfigureAwait(false); }
                catch (Exception ex)
                {
                    _log("COULD NOT PROTECT (" + ex.Message + "): flattening " + b.Account.Name);
                    EmergencyFlatten(b);
                    b.Outcome.TrySetResult("UNKNOWN: protective submit failed, account flattened; reconcile");
                }
                finally { b.Gate.Release(); }
            });
        }

        async Task ProtectLocked(Bracket b, int qty)
        {
            if (qty <= b.ProtectedQty) return; // already covered
            // The position must really exist with the entry's sign and at least this size. NinjaTrader updates positions
            // a moment around the order event, so look for up to ~1 s before concluding it is gone.
            int net = 0;
            for (int i = 0; i < 20; i++)
            {
                net = NetPos(b.Account, b.Instrument);
                if (net != 0 && (net > 0) == b.EntryBuy && Math.Abs(net) >= qty) break;
                await Task.Delay(50).ConfigureAwait(false);
            }
            bool posOk = net != 0 && (net > 0) == b.EntryBuy && Math.Abs(net) >= qty;
            bool closed; lock (_gate) closed = b.Closed;
            if (closed || !posOk)
            {
                // No protective order is ever submitted for a position that is gone, and none is left resting.
                lock (_gate) { b.Closed = true; }
                CancelBracketOrders(b);
                if (net != 0 && (net > 0) == b.EntryBuy)
                {
                    _log("Entry filled after the bracket was closed: flattening " + b.Account.Name + " rather than leave it unprotected");
                    EmergencyFlatten(b);
                }
                b.Outcome.TrySetResult("UNKNOWN: position not as expected after the fill (net " + net + "); no protective orders submitted; reconcile");
                return;
            }
            if (!b.ProtectiveSent)
            {
                if (qty != b.Qty)
                    CreateProtective(b, qty, b.EntryBuy, b.StopPrice, b.TargetPrice, b.Stop.Name, b.Target.Name);
                b.ProtectiveSent = true;
                b.Account.Submit(new[] { b.Stop, b.Target }); // two orders, one OCO id
            }
            else
            {
                // Later partial fill: resize the working OCO pair. VERIFY: Order.QuantityChanged + Account.Change.
                b.Stop.QuantityChanged = qty; b.Target.QuantityChanged = qty;
                b.Account.Change(new[] { b.Stop, b.Target });
            }
            b.ProtectedQty = qty;
            b.Outcome.TrySetResult(null);
        }

        void CancelBracketOrders(Bracket b)
        {
            try
            {
                var rest = new List<Order>();
                foreach (Order o in LiveOrders(b.Account))
                    if (o.Name != null && o.Name.StartsWith("AR-" + b.ClOrdId + "-", StringComparison.Ordinal)) rest.Add(o);
                if (rest.Count > 0) b.Account.Cancel(rest);
            }
            catch (Exception ex) { _log("Could not cancel leftover orders: " + ex.Message); }
        }

        void EmergencyFlatten(Bracket b)
        {
            try { b.Account.Flatten(new List<Instrument> { b.Instrument }); }
            catch (Exception ex) { _log("EMERGENCY FLATTEN FAILED: " + ex.Message + ". Close the position by hand NOW."); }
        }
    }
}
