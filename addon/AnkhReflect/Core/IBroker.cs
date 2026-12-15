// The seam between the protocol (Core, testable anywhere) and NinjaTrader (NT8/AnkhReflectAddOn.cs).
// Contract names reaching a broker are NinjaTrader instrument names ("MNQ 12-26"); the dispatcher converts.
using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace AnkhReflect.Core
{
    /// <summary>
    /// Thrown by a broker. Unknown=true means "the order MAY have reached the broker" (e.g. exception after submit):
    /// Paytience must reconcile, never resend. Unknown=false means nothing was done.
    /// </summary>
    public sealed class BrokerException : Exception
    {
        public bool Unknown { get; private set; }
        public BrokerException(string message, bool unknown) : base(message) { Unknown = unknown; }
    }

    public sealed class PositionInfo
    {
        public string Symbol;      // root, e.g. MNQ
        public string Contract;    // NinjaTrader name, e.g. "MNQ 12-26"
        public int NetPos;         // signed
        public decimal NetPrice;
    }

    public sealed class WorkingOrderInfo
    {
        public string OrderId;
        public string Contract;    // NinjaTrader name
        public string Action;      // "Buy" | "Sell"
        public int Qty;
        public string OrderType;   // "Market" | "Limit" | "Stop"
        public decimal? Price;     // limit price
        public decimal? StopPrice;
    }

    public sealed class AccountSnapshot
    {
        public string Name;
        public decimal? NetLiq;    // null = not available (never guessed)
        public decimal? OpenPnl;
        public string Error;       // set instead of data when this account cannot be read
        public bool IsSimulated;   // NinjaTrader simulation account (Sim101, Playback, Backtest...): never real money
        public bool Disconnected;  // its NinjaTrader connection is not connected: nothing can be traded on it from here
        public List<PositionInfo> Positions = new List<PositionInfo>();
        public List<WorkingOrderInfo> WorkingOrders = new List<WorkingOrderInfo>();
    }

    public sealed class PlaceBracketRequest
    {
        public string Account;
        public string Contract;    // NinjaTrader name
        public string Action;      // "buy" | "sell"
        public int Qty;
        public string OrderType;   // "market" | "limit"
        public decimal? LimitPrice;
        public decimal StopLoss;
        public decimal TakeProfit;
        public string ClOrdId;
        public bool AddOn;         // D196: same-direction second leg / add, approved by Paytience
    }

    public sealed class BracketResult
    {
        public string OrderId, StopId, TpId;
    }

    /// <summary>Read-only answer to order_status (D244): what NinjaTrader knows about AR-&lt;clOrdId&gt;-E/-S/-T.</summary>
    public sealed class OrderStatusInfo
    {
        public bool Found;         // false: no entry order with that name in the account today
        public string EntryState;  // NinjaTrader order state name, e.g. "Filled", "Working", "Rejected"
        public int FilledQty;
        public decimal? AvgPrice;  // null when nothing filled
        public string StopId, StopState, TargetId, TargetState; // null when that order does not exist
    }

    public sealed class FillEvent
    {
        public string Account, ExecutionId, OrderId, Contract;
        public string Action;      // "Buy" | "Sell"
        public int Qty;
        public decimal Price;
        public DateTime Timestamp; // UTC
    }

    public sealed class PnlEvent
    {
        public string Account;
        public decimal? NetLiq, OpenPnl;
        public DateTime Timestamp; // UTC
    }

    public sealed class BrokerStatus
    {
        public bool Connected;     // NinjaTrader side usable (at least one connected account)
        public List<string> Accounts = new List<string>();
    }

    public interface IBroker
    {
        IReadOnlyList<string> AccountNames();
        Task<IReadOnlyList<AccountSnapshot>> SnapshotAsync();
        Task<BracketResult> PlaceBracketAsync(PlaceBracketRequest request);
        Task ModifyStopAsync(string account, string orderId, decimal stopPrice);
        /// <summary>Cancels unfilled ENTRY orders only. Protective orders of an open position are NEVER cancelled here
        /// (that would strip its stop); returns how many protective orders were kept working.</summary>
        Task<int> CancelAllAsync(string account);
        /// <summary>Cancels an unfilled ENTRY order, or a LEFTOVER AR-…-S/-T order when the account is flat in that instrument
        /// (D244: NinjaTrader's PC-side OCO can leave a stop working after the target filled). Must throw
        /// BrokerException(unknown:false) for any protective order while a position is open.</summary>
        Task CancelOrderAsync(string account, string orderId);
        /// <summary>Closes the account's positions and cancels its working orders. With a contract (e.g. "MNQ 03-27"),
        /// only that contract's position and orders; other instruments are left alone. Null = whole account.</summary>
        Task FlattenAsync(string account, string contract = null);
        /// <summary>READ-ONLY (never takes the mutation mutex, never changes anything): state of AR-&lt;clOrdId&gt;-E/-S/-T.</summary>
        Task<OrderStatusInfo> OrderStatusAsync(string account, string clOrdId);
        BrokerStatus Status();

        /// <summary>All fills seen since the add-on started (re-sent as the history frame after every (re)connect).</summary>
        IReadOnlyList<FillEvent> SessionFills();
        /// <summary>Current P&amp;L of every account (pushed at least every 5 s).</summary>
        IReadOnlyList<PnlEvent> PnlSnapshot();

        event Action<FillEvent> FillReceived;
        event Action<PnlEvent> PnlUpdated;
    }
}
