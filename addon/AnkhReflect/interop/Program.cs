// Console host: C# Core + FakeBroker, driven over stdin by interop/run_interop.py.
//   Interop --url ws://127.0.0.1:PORT/api/ankh/ws --secret S [--accounts A,B] [--backoff-ms 300]
// stdout lines:  STATE <state> | <text>      FATAL <code>      READY
// stdin commands: price <p> | ext <acct> <Buy|Sell> <qty> <price> | drop | gapfill <acct> <Buy|Sell> <qty> <price>
//                 | fillwork <acct> <orderId> <price> | quit
using System;
using System.Globalization;
using System.Threading;
using System.Threading.Tasks;
using AnkhReflect.Core;
using AnkhReflect.Tests;

static class Program
{
    static string Arg(string[] a, string k, string d)
    {
        int i = Array.IndexOf(a, k);
        return i >= 0 && i + 1 < a.Length ? a[i + 1] : d;
    }

    static async Task<int> Main(string[] a)
    {
        var broker = new FakeBroker(Arg(a, "--accounts", "LTP100K1").Split(','));
        var ms = TimeSpan.FromMilliseconds(int.Parse(Arg(a, "--backoff-ms", "300")));
        var opt = new RelayOptions
        {
            Url = new Uri(Arg(a, "--url", "")), Token = Arg(a, "--secret", ""), Version = "interop-0.1",
            BackoffMin = ms, BackoffMax = ms, PingEvery = TimeSpan.FromSeconds(10), PnlEvery = TimeSpan.FromSeconds(1),
        };
        var rc = new RelayClient(opt, broker, new CommandDispatcher(broker, null, () => 2026), s => Console.WriteLine("LOG " + s));
        rc.StatusChanged += (st, text) => Console.WriteLine("STATE " + st + " | " + text);
        using var cts = new CancellationTokenSource();
        var run = rc.RunAsync(cts.Token);
        Console.WriteLine("READY");

        var stdin = Task.Run(() =>
        {
            string line;
            while ((line = Console.ReadLine()) != null)
            {
                var p = line.Split(' ');
                try
                {
                    switch (p[0])
                    {
                        case "price": broker.SetPrice(decimal.Parse(p[1], CultureInfo.InvariantCulture)); break;
                        case "ext": broker.ExternalFill(p[1], p[2], int.Parse(p[3]), decimal.Parse(p[4], CultureInfo.InvariantCulture)); break;
                        case "fillwork": broker.FillWorking(p[1], p[2], decimal.Parse(p[3], CultureInfo.InvariantCulture)); break;
                        case "drop": rc.AbortConnection(); break;
                        case "gapfill":
                            // The network dies; while the add-on is offline the user trades by hand; then the add-on reconnects.
                            rc.AbortConnection();
                            while (rc.IsConnected) Thread.Sleep(5);
                            broker.ExternalFill(p[1], p[2], int.Parse(p[3]), decimal.Parse(p[4], CultureInfo.InvariantCulture));
                            break;
                        case "quit": Console.WriteLine("OK quit"); cts.Cancel(); return;
                    }
                    Console.WriteLine("OK " + p[0]);
                }
                catch (Exception e) { Console.WriteLine("ERR " + p[0] + " " + e.Message); }
            }
            cts.Cancel();
        });

        await run;
        if (rc.State == RelayState.Stopped && rc.FatalCode != 0) { Console.WriteLine("FATAL " + rc.FatalCode); return 3; }
        return 0;
    }
}
