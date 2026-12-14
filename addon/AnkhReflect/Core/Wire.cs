// Converts models to the JSON shapes of docs/ANKHREFLECT_SPEC.md. Decimals are strings; qty / netPos are numbers.
using System;
using System.Collections.Generic;

namespace AnkhReflect.Core
{
    public static class Wire
    {
        static object D(decimal? v) { return v.HasValue ? (object)v.Value : null; }

        public static Dictionary<string, object> OrderStatus(OrderStatusInfo s)
        {
            return new Dictionary<string, object>
            {
                { "found", s.Found }, { "entryState", s.EntryState }, { "filledQty", s.FilledQty }, { "avgPrice", D(s.AvgPrice) },
                { "stopId", s.StopId }, { "stopState", s.StopState }, { "targetId", s.TargetId }, { "targetState", s.TargetState },
            };
        }

        public static Dictionary<string, object> Snapshot(IEnumerable<AccountSnapshot> accounts)
        {
            var list = new List<object>();
            foreach (AccountSnapshot a in accounts)
            {
                var o = new Dictionary<string, object> { { "name", a.Name }, { "netLiq", D(a.NetLiq) }, { "openPnl", D(a.OpenPnl) } };
                if (!string.IsNullOrEmpty(a.Error)) o["error"] = a.Error;
                var pos = new List<object>();
                foreach (PositionInfo p in a.Positions)
                    pos.Add(new Dictionary<string, object>
                    {
                        { "symbol", ContractMap.Root(p.Symbol ?? p.Contract) },
                        { "contract", ContractMap.FromNinjaTrader(p.Contract) },
                        { "netPos", p.NetPos },
                        { "netPrice", p.NetPrice },
                    });
                var ords = new List<object>();
                foreach (WorkingOrderInfo w in a.WorkingOrders)
                {
                    var wo = new Dictionary<string, object>
                    {
                        { "orderId", w.OrderId },
                        { "symbol", ContractMap.Root(w.Contract) },
                        { "contract", ContractMap.FromNinjaTrader(w.Contract) },
                        { "action", w.Action },
                        { "qty", w.Qty },
                        { "orderType", w.OrderType },
                    };
                    if (w.Price.HasValue) wo["price"] = w.Price.Value;
                    if (w.StopPrice.HasValue) wo["stopPrice"] = w.StopPrice.Value;
                    ords.Add(wo);
                }
                o["positions"] = pos;
                o["workingOrders"] = ords;
                list.Add(o);
            }
            return new Dictionary<string, object> { { "accounts", list } };
        }

        public static Dictionary<string, object> Fill(FillEvent f, bool withType)
        {
            var o = new Dictionary<string, object>();
            if (withType) o["type"] = "fill";
            o["account"] = f.Account;
            o["executionId"] = f.ExecutionId;
            o["orderId"] = f.OrderId;
            o["symbol"] = ContractMap.Root(f.Contract);
            o["action"] = f.Action;
            o["qty"] = f.Qty;
            o["price"] = f.Price;
            o["timestamp"] = f.Timestamp;
            return o;
        }

        public static Dictionary<string, object> Pnl(PnlEvent p)
        {
            return new Dictionary<string, object>
            {
                { "type", "pnl" }, { "account", p.Account }, { "netLiq", D(p.NetLiq) }, { "openPnl", D(p.OpenPnl) }, { "timestamp", p.Timestamp },
            };
        }

        public static string Hello(string token, string version, IEnumerable<string> accounts)
        {
            return Json.Write(new Dictionary<string, object>
            {
                { "type", "hello" }, { "token", token }, { "version", version }, { "accounts", new List<string>(accounts) },
            });
        }

        public static string History(IEnumerable<FillEvent> fills)
        {
            var l = new List<object>();
            foreach (FillEvent f in fills) l.Add(Fill(f, false));
            return Json.Write(new Dictionary<string, object> { { "type", "history" }, { "fills", l } });
        }
    
        /// <summary>Health check: the app sends {"type":"ping","t":&lt;ms&gt;}; answer {"type":"pong","t":&lt;same&gt;}.
        /// Returns null for anything that is not a ping with an integer t (nothing to answer).</summary>
        public static string Pong(string frame)
        {
            Dictionary<string, object> msg;
            try { msg = Json.Obj(Json.Parse(frame)); }
            catch (JsonException) { return null; }
            object t;
            try { if (Json.Str(msg, "type", false) != "ping") return null; }
            catch (JsonException) { return null; }
            if (!msg.TryGetValue("t", out t) || !(t is long)) return null;
            return Json.Write(new Dictionary<string, object> { { "type", "pong" }, { "t", (long)t } });
        }
    }
}
