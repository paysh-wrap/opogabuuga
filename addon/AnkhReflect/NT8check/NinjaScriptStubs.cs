// Hand-written stand-ins for the NinjaScript API names AS WE BELIEVE THEM (from the public help guide). Used ONLY to compile-check
// NT8/*.cs for syntax and typing on a machine without NinjaTrader. It proves nothing about the real API: see the VERIFY comments.
using System;
using System.Collections.Generic;
using System.Windows;
using System.Windows.Controls;
namespace NinjaTrader.Core { public static class Globals { public static string UserDataDir = ""; public static DateTime MaxDate = DateTime.MaxValue; } }
namespace NinjaTrader.Code { public static class Output { public static void Process(string s, NinjaTrader.NinjaScript.PrintTo p) { } } }
namespace NinjaTrader.Cbi {
  public enum ConnectionStatus { Connected, Disconnected }
  public class Connection { public ConnectionStatus Status; }
  public enum OrderState { Accepted, Cancelled, CancelPending, CancelSubmitted, ChangePending, ChangeSubmitted, Filled, Initialized, PartFilled, Rejected, Submitted, TriggerPending, Unknown, Working }
  public enum OrderType { Market, Limit, StopMarket, StopLimit, MIT }
  public enum OrderAction { Buy, BuyToCover, Sell, SellShort }
  public enum OrderEntry { Automated, Manual }
  public enum TimeInForce { Day, Gtc }
  public enum MarketPosition { Long, Short, Flat }
  public enum AccountItem { NetLiquidation, UnrealizedProfitLoss }
  public enum Currency { UsDollar }
  public enum ErrorCode { NoError }
  public class MasterInstrument { public string Name; public double RoundToTickSize(double d) { return d; } }
  public class Instrument { public string FullName; public MasterInstrument MasterInstrument; public NinjaTrader.Data.MarketData MarketData; public static Instrument GetInstrument(string n) { return null; } }
  public class Order { public string Name, OrderId, Oco; public OrderState OrderState; public OrderType OrderType; public OrderAction OrderAction; public int Quantity, Filled, QuantityChanged; public Instrument Instrument; public double LimitPrice, StopPrice, StopPriceChanged, AverageFillPrice; }
  public class Position { public Instrument Instrument; public MarketPosition MarketPosition; public int Quantity; public double AveragePrice; }
  public class Execution { public string ExecutionId; public Order Order; public Instrument Instrument; public double Price; public int Quantity; public DateTime Time; }
  public class ExecutionEventArgs : EventArgs { public Execution Execution; public string ExecutionId; public double Price; public int Quantity; public DateTime Time; }
  public class OrderEventArgs : EventArgs { public Order Order; public OrderState OrderState; public int Filled; public ErrorCode Error; }
  public class AccountItemEventArgs : EventArgs { public AccountItem AccountItem; }
  public class Account {
    public static List<Account> All = new List<Account>();
    public string Name; public Connection Connection;
    public List<Order> Orders; public List<Position> Positions; public List<Execution> Executions;
    public event EventHandler<ExecutionEventArgs> ExecutionUpdate; public event EventHandler<OrderEventArgs> OrderUpdate; public event EventHandler<AccountItemEventArgs> AccountItemUpdate;
    public double Get(AccountItem i, Currency c) { return 0; }
    public Order CreateOrder(Instrument i, OrderAction a, OrderType t, OrderEntry oe, TimeInForce tif, int q, double l, double s, string oco, string name, DateTime gtd, object custom) { return null; }
    public void Submit(IEnumerable<Order> o) { } public void Change(IEnumerable<Order> o) { } public void Cancel(IEnumerable<Order> o) { } public void Flatten(ICollection<Instrument> i) { }
  }
}
namespace NinjaTrader.NinjaScript {
  public enum PrintTo { OutputTab1 } public enum State { SetDefaults, Configure, Active, Terminated }
  public class AddOnBase { public string Name, Description; public State State; protected virtual void OnStateChange() { } protected virtual void OnWindowCreated(Window w) { } protected virtual void OnWindowDestroyed(Window w) { } }
}
namespace NinjaTrader.Gui { public class ControlCenter : Window { public object FindFirst(string n) { return null; } } }
namespace NinjaTrader.Gui.Tools { public class NTMenuItem : MenuItem { } }

namespace NinjaTrader.Data {
  public enum MarketDataType { Ask, Bid, Last }
  public class MarketDataEventArgs : EventArgs { public double Price; public MarketDataType MarketDataType; }
  public class MarketData { public MarketData(NinjaTrader.Cbi.Instrument i) { } public MarketDataEventArgs Last; public event EventHandler<MarketDataEventArgs> Update; void Raise() { Update?.Invoke(this, null); } }
}
