// JSON command frame in -> broker call -> JSON reply frame out (docs/ANKHREFLECT_SPEC.md).
// Rules (safety): ok:false+unknown:true whenever the outcome can't be known; a mutation is NEVER retried here;
// unknown ops are rejected; bad arguments are rejected BEFORE the broker is touched (known not done).
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace AnkhReflect.Core
{
    /// <summary>Audit #5 add-on side limits. Defaults = today's behaviour: empty allow-list = every account, 0 = no daily cap.
    /// Only place_bracket is limited; flatten / cancel / modify_stop are NEVER blocked by these.</summary>
    public sealed class SafetyLimits
    {
        public IList<string> AllowedAccounts = new List<string>();
        public int MaxOrdersPerAccountPerDay;
    }

    public sealed class CommandDispatcher
    {
        readonly IBroker _broker;
        readonly TimeSpan _timeout;
        readonly Func<int> _year;
        // One mutation at a time: two overlapping order commands could interleave inside NinjaTrader.
        readonly SemaphoreSlim _mutex = new SemaphoreSlim(1, 1);
        // Largest Lucid cap is 100 micros (150K); anything above is a bug upstream (security audit 2026-12-08 #5).
        public const int MaxQty = 100;

        readonly SafetyLimits _limits;
        readonly Func<DateTime> _now;
        readonly object _limitLock = new object();
        readonly Dictionary<string, int> _placed = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        DateTime _placedDay = DateTime.MinValue;

        public CommandDispatcher(IBroker broker, TimeSpan? commandTimeout = null, Func<int> yearProvider = null,
            SafetyLimits limits = null, Func<DateTime> nowProvider = null)
        {
            _limits = limits ?? new SafetyLimits();
            _now = nowProvider ?? (() => DateTime.Now);
            _broker = broker;
            _timeout = commandTimeout ?? TimeSpan.FromSeconds(8); // Paytience waits 10 s
            _year = yearProvider ?? (() => DateTime.UtcNow.Year);
        }

        static bool IsMutation(string op)
        {
            return op == "place_bracket" || op == "modify_stop" || op == "cancel_all" || op == "cancel_order" || op == "flatten";
        }

        /// <summary>Returns the reply frame, or null when the frame is not a command (nothing to answer).</summary>
        public async Task<string> HandleAsync(string frame)
        {
            Dictionary<string, object> msg;
            try { msg = Json.Obj(Json.Parse(frame)); }
            catch (JsonException) { return null; } // unreadable: cannot even know the id
            if (Json.Str(msg, "type", false) != "cmd") return null;

            string id = "";
            try { id = Json.Str(msg, "id", false) ?? ""; } catch (JsonException) { }
            string op = null;
            try { op = Json.Str(msg, "op", false); } catch (JsonException) { }

            if (id.Length == 0) return Fail(id, "missing command id", false);
            if (op == null) return Fail(id, "missing op", false);
            bool mutation = IsMutation(op);
            if (!mutation && op != "snapshot" && op != "status" && op != "order_status") return Fail(id, "unknown op " + Trunc(op), false);

            Dictionary<string, object> args;
            try
            {
                object a;
                args = msg.TryGetValue("args", out a) && a != null ? Json.Obj(a) : new Dictionary<string, object>();
            }
            catch (JsonException e) { return Fail(id, "bad args: " + e.Message, false); }

            Func<Task<Dictionary<string, object>>> work;
            try { work = Prepare(op, args); }
            catch (JsonException e) { return Fail(id, "bad args: " + e.Message, false); }
            catch (ArgumentException e) { return Fail(id, "bad args: " + e.Message, false); }

            if (op == "place_bracket")
            {
                string refusal = CheckLimits(Account(args)); // args were validated by Prepare above
                if (refusal != null) return Fail(id, refusal, false); // nothing reached the broker
            }

            bool locked = false;
            bool handOver = false; // true: the broker call outlived the timeout; its completion releases the mutex
            try
            {
                if (mutation)
                {
                    if (!await _mutex.WaitAsync(TimeSpan.FromMilliseconds(_timeout.TotalMilliseconds / 2)).ConfigureAwait(false))
                        return Fail(id, "add-on busy with another order command; nothing was sent to the broker", false);
                    locked = true;
                }
                Task<Dictionary<string, object>> t = work();
                Task done = await Task.WhenAny(t, Task.Delay(_timeout)).ConfigureAwait(false);
                if (done != t)
                {
                    // The call may still be running inside the broker: keep the mutex until it really finishes so no
                    // second order command can overlap it. Later mutations are refused as "busy" (nothing sent).
                    handOver = true;
                    Task observed = t.ContinueWith(x => { var ignore = x.Exception; _mutex.Release(); });
                    return Fail(id, "broker did not answer in time", mutation); // a mutation may still complete: unknown
                }
                return Ok(id, await t.ConfigureAwait(false));
            }
            catch (BrokerException e)
            {
                return Fail(id, e.Message, mutation && e.Unknown);
            }
            catch (Exception e)
            {
                // Anything unexpected after a submit might have reached the broker: say so, never guess "not done".
                return Fail(id, e.GetType().Name + ": " + e.Message, mutation);
            }
            finally
            {
                if (locked && !handOver) _mutex.Release();
            }
        }

        /// <summary>Null = allowed (and counted). Counts attempts that reach the broker, per account, per local day.</summary>
        string CheckLimits(string acct)
        {
            lock (_limitLock)
            {
                if (_limits.AllowedAccounts != null && _limits.AllowedAccounts.Count > 0)
                {
                    bool ok = false;
                    foreach (string a in _limits.AllowedAccounts)
                        if (string.Equals((a ?? "").Trim(), acct.Trim(), StringComparison.OrdinalIgnoreCase)) { ok = true; break; }
                    if (!ok) return "account " + Trunc(acct) + " is not on the add-on allow-list; order refused, nothing was sent to the broker";
                }
                int cap = _limits.MaxOrdersPerAccountPerDay;
                if (cap > 0)
                {
                    DateTime day = _now().Date;
                    if (day != _placedDay) { _placed.Clear(); _placedDay = day; }
                    int n;
                    _placed.TryGetValue(acct.Trim(), out n);
                    if (n >= cap) return "daily order cap (" + cap + ") reached for " + Trunc(acct) + "; order refused, nothing was sent to the broker";
                    _placed[acct.Trim()] = n + 1;
                }
                return null;
            }
        }

        Func<Task<Dictionary<string, object>>> Prepare(string op, Dictionary<string, object> a)
        {
            switch (op)
            {
                case "snapshot":
                    return async () => Wire.Snapshot(await _broker.SnapshotAsync().ConfigureAwait(false));
                case "status":
                    return () =>
                    {
                        BrokerStatus s = _broker.Status();
                        return Task.FromResult(new Dictionary<string, object>
                        {
                            { "connected", s.Connected }, { "accounts", new List<string>(s.Accounts) },
                        });
                    };
                case "order_status": // read-only: never under the mutation mutex, never unknown
                    {
                        string acct = Account(a), cl = Json.Str(a, "clOrdId", true);
                        if (cl.Length == 0 || cl.Length > 64) throw new ArgumentException("clOrdId");
                        return async () => Wire.OrderStatus(await _broker.OrderStatusAsync(acct, cl).ConfigureAwait(false));
                    }
                case "place_bracket":
                    {
                        PlaceBracketRequest r = ParseBracket(a);
                        return async () =>
                        {
                            BracketResult b = await _broker.PlaceBracketAsync(r).ConfigureAwait(false);
                            return new Dictionary<string, object> { { "orderId", b.OrderId }, { "stopId", b.StopId }, { "tpId", b.TpId } };
                        };
                    }
                case "modify_stop":
                    {
                        string acct = Account(a), oid = Json.Str(a, "orderId", true);
                        decimal px = Json.Dec(a, "stopPrice", true).Value;
                        if (oid.Length == 0 || px <= 0) throw new ArgumentException("orderId / stopPrice");
                        return async () => { await _broker.ModifyStopAsync(acct, oid, px).ConfigureAwait(false); return new Dictionary<string, object>(); };
                    }
                case "cancel_all":
                    {
                        string acct = Account(a);
                        return async () =>
                        {
                            int kept = await _broker.CancelAllAsync(acct).ConfigureAwait(false);
                            return new Dictionary<string, object> { { "keptProtective", kept } };
                        };
                    }
                case "cancel_order":
                    {
                        string acct = Account(a), oid = Json.Str(a, "orderId", true);
                        if (oid.Length == 0) throw new ArgumentException("orderId");
                        return async () => { await _broker.CancelOrderAsync(acct, oid).ConfigureAwait(false); return new Dictionary<string, object>(); };
                    }
                case "flatten":
                    {
                        string acct = Account(a), contract = Json.Str(a, "contract", false) ?? "";
                        if (contract.Length > 64) throw new ArgumentException("contract");
                        string only = contract.Length == 0 ? null : contract;
                        return async () => { await _broker.FlattenAsync(acct, only).ConfigureAwait(false); return new Dictionary<string, object>(); };
                    }
            }
            throw new ArgumentException("unknown op"); // unreachable: filtered above
        }

        static string Account(Dictionary<string, object> a)
        {
            string acct = Json.Str(a, "account", true);
            if (acct.Trim().Length == 0 || acct.Length > 64) throw new ArgumentException("account");
            return acct;
        }

        PlaceBracketRequest ParseBracket(Dictionary<string, object> a)
        {
            var r = new PlaceBracketRequest();
            r.Account = Account(a);
            r.Contract = ContractMap.ToNinjaTrader(Json.Str(a, "contract", true), _year());
            string act = Json.Str(a, "action", true).ToLowerInvariant();
            if (act != "buy" && act != "sell") throw new ArgumentException("action must be buy or sell");
            r.Action = act;
            r.Qty = Json.Int(a, "qty", true).Value;
            if (r.Qty < 1 || r.Qty > MaxQty) throw new ArgumentException("qty out of range");
            string ot = Json.Str(a, "orderType", true).ToLowerInvariant();
            if (ot != "market" && ot != "limit") throw new ArgumentException("orderType must be market or limit");
            r.OrderType = ot;
            r.LimitPrice = Json.Dec(a, "limitPrice", ot == "limit");
            r.StopLoss = Json.Dec(a, "stopLoss", true).Value;
            r.TakeProfit = Json.Dec(a, "takeProfit", true).Value;
            r.ClOrdId = Json.Str(a, "clOrdId", true);
            object ao; r.AddOn = a.TryGetValue("addOn", out ao) && ao is bool && (bool)ao;
            if (r.ClOrdId.Length == 0 || r.ClOrdId.Length > 64) throw new ArgumentException("clOrdId");
            if (r.StopLoss <= 0 || r.TakeProfit <= 0) throw new ArgumentException("stopLoss / takeProfit must be positive");
            bool buy = act == "buy";
            if (buy ? r.StopLoss >= r.TakeProfit : r.StopLoss <= r.TakeProfit)
                throw new ArgumentException("stop and target are on the wrong sides of each other");
            if (r.LimitPrice.HasValue)
            {
                decimal l = r.LimitPrice.Value;
                if (l <= 0 || (buy ? !(r.StopLoss < l && l < r.TakeProfit) : !(r.TakeProfit < l && l < r.StopLoss)))
                    throw new ArgumentException("limit price must lie between stop and target");
            }
            return r;
        }

        static string Trunc(string s) { return s.Length > 40 ? s.Substring(0, 40) : s; }

        static string Ok(string id, Dictionary<string, object> result)
        {
            return Json.Write(new Dictionary<string, object> { { "type", "reply" }, { "id", id }, { "ok", true }, { "result", result } });
        }

        static string Fail(string id, string error, bool unknown)
        {
            return Json.Write(new Dictionary<string, object>
            {
                { "type", "reply" }, { "id", id }, { "ok", false }, { "error", error }, { "unknown", unknown },
            });
        }
    }
}
