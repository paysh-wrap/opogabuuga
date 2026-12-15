// Automatic Sim self-test on the first start of a NEW add-on version (setting autoSelfTestOnStart, default false; the installer sets it).
// Pure Core logic so it is unit-tested with FakeBroker. Rules: Sim accounts ONLY (SelfTestRunner.AccountAllowed), never blocks the
// caller (the NT8 layer runs this on a worker thread), waits for market data with a timeout, skips (and does NOT record the version)
// when there is no Sim account / no price / the Sim account is not flat, records the version once a run actually happened (PASS or FAIL).
// C# 7.3 / net48 compatible.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

namespace AnkhReflect.Core
{
    public enum AutoSelfTestOutcome { Skipped, Passed, Failed }

    public static class AutoSelfTest
    {
        /// <summary>Sim101 (default; priced by the Simulated Data Feed), else Playback101, else the first allowed Sim* account, else null.</summary>
        public static string PickSimAccount(IEnumerable<string> names)
        {
            List<string> l = (names ?? new string[0]).ToList();
            string s101 = l.FirstOrDefault(n => string.Equals(n, "Sim101", StringComparison.OrdinalIgnoreCase));
            if (s101 != null) return s101;
            string pb = l.FirstOrDefault(n => string.Equals(n, "Playback101", StringComparison.OrdinalIgnoreCase));
            if (pb != null) return pb;
            return l.FirstOrDefault(n => SelfTestRunner.AccountAllowed(n));
        }

        /// <summary>True when it is safe to switch the Paytience link off for a test: weekends, and weekdays outside 06:00-17:00 Eastern
        /// (the app trades 06:45-16:44 ET; a test must never take the link away while orders can be placed).</summary>
        public static bool QuietNow(DateTime easternNow)
        {
            if (easternNow.DayOfWeek == DayOfWeek.Saturday || easternNow.DayOfWeek == DayOfWeek.Sunday) return true;
            int minutes = easternNow.Hour * 60 + easternNow.Minute;
            return minutes < 6 * 60 || minutes >= 17 * 60;
        }

        /// <summary>Eastern time from the PC clock (Windows id first, IANA id as a fallback).</summary>
        public static DateTime EasternNow()
        {
            DateTime utc = DateTime.UtcNow;
            foreach (string id in new[] { "Eastern Standard Time", "America/New_York" })
            {
                try { return TimeZoneInfo.ConvertTimeFromUtc(utc, TimeZoneInfo.FindSystemTimeZoneById(id)); } catch (Exception) { }
            }
            return utc.AddHours(-5); // last resort: EST; at worst the window is an hour off
        }

        /// <summary>Any account that is NOT a Sim account and has a position or a working order, or cannot be read: the test must not run.</summary>
        public static string LiveExposure(IEnumerable<AccountSnapshot> snap)
        {
            foreach (AccountSnapshot x in snap ?? new AccountSnapshot[0])
            {
                if (SelfTestRunner.AccountAllowed(x.Name)) continue;
                if (x.IsSimulated) continue; // simulation accounts (Playback, Backtest, ...) carry no real money
                if (x.Disconnected) continue; // not connected in NinjaTrader: no order can reach it, with or without the Paytience link
                if (string.Equals(x.Name, "Backtest", StringComparison.OrdinalIgnoreCase)) continue; // NinjaTrader's internal Strategy Analyzer account: simulated, often unreadable
                if (!string.IsNullOrEmpty(x.Error)) return x.Name + " is not readable";
                if (x.Positions.Count != 0 || x.WorkingOrders.Count != 0) return x.Name + " has an open position or working order";
            }
            return null;
        }

        public static bool ShouldRun(bool autoEnabled, string version, string testedVersion)
        {
            return autoEnabled && !string.IsNullOrEmpty(version) && !string.Equals(version, testedVersion ?? "", StringComparison.Ordinal);
        }

        /// <param name="beforeRun">called once, only when a run is certain (account flat, price present), before the first order</param>
        /// <param name="markTested">called with the version once a run really happened (never for a skip)</param>
        public static async Task<AutoSelfTestOutcome> RunAsync(IBroker broker, Func<string, decimal?> lastPrice, Func<string, string, string> ocoOf,
            Action<string> report, string version, Action<string> markTested, CancellationToken ct,
            int pollMs = 5000, int maxWaitMs = 600000, Func<DateTime> now = null, int stepWaitMs = 10000, Action beforeRun = null,
            Func<DateTime> easternNow = null)
        {
            Func<DateTime> clock = now ?? (() => DateTime.UtcNow);
            Func<DateTime> eastern = easternNow ?? EasternNow;
            if (!QuietNow(eastern()))
            { report("AUTO-SELFTEST SKIPPED  market hours (06:00-17:00 ET on weekdays). It will try again at the next NinjaTrader start outside those hours."); return AutoSelfTestOutcome.Skipped; }
            IReadOnlyList<string> candidates = ContractMap.SelfTestCandidates("MNQ", clock());
            string contract = candidates[0];
            DateTime end = DateTime.UtcNow.AddMilliseconds(maxWaitMs);
            string acct = null; string why = "";
            while (true)
            {
                ct.ThrowIfCancellationRequested();
                acct = PickSimAccount(broker.AccountNames());
                if (acct == null) why = "no Sim account visible (connect Simulated Data Feed or Playback)";
                else
                {
                    string withPx = candidates.FirstOrDefault(c => { decimal? v = lastPrice(c); return v.HasValue && v.Value > 0; });
                    if (withPx == null) why = "no market price for " + string.Join(" or ", candidates) + " yet (connect Simulated Data Feed, or start Playback)";
                    else { why = ""; contract = withPx; }
                }
                if (why.Length == 0 || DateTime.UtcNow >= end) break;
                await Task.Delay(pollMs, ct);
            }
            if (why.Length > 0) { report("AUTO-SELFTEST SKIPPED  " + why + ". It will try again at the next NinjaTrader start."); return AutoSelfTestOutcome.Skipped; }
            // Never take the Paytience link away while a real account has anything open (or cannot be read).
            string exposure = LiveExposure(await broker.SnapshotAsync());
            if (exposure != null)
            { report("AUTO-SELFTEST SKIPPED  " + exposure + ". It will try again at the next NinjaTrader start."); return AutoSelfTestOutcome.Skipped; }
            if (!QuietNow(eastern()))
            { report("AUTO-SELFTEST SKIPPED  market hours began while waiting."); return AutoSelfTestOutcome.Skipped; }
            // Never start on a Sim account that is busy: the runner itself also refuses a non-flat account.
            IReadOnlyList<AccountSnapshot> snap = await broker.SnapshotAsync();
            AccountSnapshot a = snap.FirstOrDefault(x => string.Equals(x.Name, acct, StringComparison.OrdinalIgnoreCase));
            if (a == null || !string.IsNullOrEmpty(a.Error) || a.Positions.Count != 0 || a.WorkingOrders.Count != 0)
            { report("AUTO-SELFTEST SKIPPED  " + acct + " is not flat / not readable. Clear it and restart NinjaTrader."); return AutoSelfTestOutcome.Skipped; }
            if (beforeRun != null) { try { beforeRun(); } catch (Exception) { } } // e.g. switch the Paytience link off
            report("AUTO-SELFTEST START  version " + version + " on " + acct + " (Sim only)");
            var runner = new SelfTestRunner(broker, lastPrice, ocoOf, report, clock, 0.25m, stepWaitMs);
            bool ok = await runner.RunAsync(acct, null, contract);
            try { markTested(version); } catch (Exception) { }
            report(ok ? "RESULT: PASS" : "RESULT: FAIL (see above)");
            return ok ? AutoSelfTestOutcome.Passed : AutoSelfTestOutcome.Failed;
        }
    }
}
