using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Threading;
using AnkhReflect.Core;

namespace AnkhReflect.Tests
{
    static partial class Program
    {
        // Fake "DPAPI": reversible and entropy-dependent, so a wrong entropy or encoding fails the round trip.
        static byte[] FakeProtect(byte[] d, byte[] e) { var o = new byte[d.Length]; for (int i = 0; i < d.Length; i++) o[i] = (byte)(d[i] ^ e[i % e.Length] ^ 0x5A); return o; }

        // Exactly the shape setup/Install-AnkhReflect.ps1 writes (setup/settings.sample.json; the PowerShell test compares the keys).
        const string InstallerFile = "{\"serverUrl\":\"wss://paytience.example.com/api/ankh/ws\",\"enabled\":true,\"secretProtected\":\"@@SEC@@\",\"allowedAccounts\":[],\"maxOrdersPerAccountPerDay\":0,\"autoSelfTestOnStart\":true,\"selfTestedVersion\":\"\"}";

        static void RegisterSettings()
        {
            T("settings: installer-format file parses (empty list, all fields, entropy round trip)", () =>
            {
                string secret = "0123456789abcdefghijklmnopqrstuvwxyzABCD";
                string enc = SettingsFile.ProtectSecret(secret, FakeProtect);
                SettingsData s = SettingsFile.Parse(InstallerFile.Replace("@@SEC@@", enc));
                Eq(s.ServerUrl, "wss://paytience.example.com/api/ankh/ws"); Eq(s.Enabled, true); Eq(s.AutoSelfTestOnStart, true);
                Eq(s.SelfTestedVersion, ""); Eq(s.AllowedAccounts.Count, 0); Eq(s.MaxOrdersPerAccountPerDay, 0);
                Eq(SettingsFile.UnprotectSecret(s.SecretProtected, FakeProtect), secret);
            });
            T("settings: the installer's shared sample file (setup/settings.sample.json) parses to the expected values", () =>
            {
                string dir = AppContext.BaseDirectory; string f = null;
                for (int i = 0; i < 10 && dir != null; i++, dir = System.IO.Path.GetDirectoryName(dir))
                {
                    string c = System.IO.Path.Combine(dir, "addon", "AnkhReflect", "setup", "settings.sample.json");
                    if (System.IO.File.Exists(c)) { f = c; break; }
                    c = System.IO.Path.Combine(dir, "setup", "settings.sample.json");
                    if (System.IO.File.Exists(c)) { f = c; break; }
                }
                True(f != null, "settings.sample.json not found");
                string text = System.IO.File.ReadAllText(f);
                SettingsData s = SettingsFile.Parse(text);
                Eq(s.ServerUrl, "wss://paytience.example.com/api/ankh/ws"); Eq(s.Enabled, true); Eq(s.AutoSelfTestOnStart, true);
                Eq(s.SelfTestedVersion, ""); Eq(s.SecretProtected, "U0FNUExFLUJBU0U2NA=="); Eq(s.AllowedAccounts.Count, 0);
                // the add-on writes the identical text back (same key order), so installer and add-on files are interchangeable
                Eq(SettingsFile.ToJson(s), text.Trim());
            });
            T("settings: write then parse round-trips every field, plain secret never in the file", () =>
            {
                var s = new SettingsData { ServerUrl = "wss://h/api/ankh/ws", Enabled = true, AutoSelfTestOnStart = true, SelfTestedVersion = "0.2.0", MaxOrdersPerAccountPerDay = 7 };
                s.AllowedAccounts.Add("LTP100K1"); s.AllowedAccounts.Add("Sim101");
                string secret = "S3cretS3cretS3cretS3cretS3cretS3cret99";
                s.SecretProtected = SettingsFile.ProtectSecret(secret, FakeProtect);
                string json = SettingsFile.ToJson(s);
                True(!json.Contains(secret), "plain secret in file");
                SettingsData b = SettingsFile.Parse(json);
                Eq(b.ServerUrl, s.ServerUrl); Eq(b.Enabled, true); Eq(b.AutoSelfTestOnStart, true); Eq(b.SelfTestedVersion, "0.2.0");
                Eq(b.MaxOrdersPerAccountPerDay, 7); Eq(string.Join(",", b.AllowedAccounts), "LTP100K1,Sim101"); Eq(b.SecretProtected, s.SecretProtected);
            });
            T("settings: entropy text, protect encoding, garbage and old files", () =>
            {
                Eq(SettingsFile.EntropyText, "AnkhReflect/v1");
                Eq(Encoding.UTF8.GetString(SettingsFile.Entropy), "AnkhReflect/v1");
                byte[] seen = null; byte[] ent = null;
                string b64 = SettingsFile.ProtectSecret("abc", (d, e) => { seen = d; ent = e; return d; });
                Eq(Encoding.UTF8.GetString(seen), "abc"); Eq(Encoding.UTF8.GetString(ent), "AnkhReflect/v1"); Eq(b64, Convert.ToBase64String(Encoding.UTF8.GetBytes("abc")));
                SettingsData g = SettingsFile.Parse("not json{");
                Eq(g.Enabled, false); Eq(g.AutoSelfTestOnStart, false); Eq(g.ServerUrl, "");
                SettingsData old = SettingsFile.Parse("{\"serverUrl\":\"wss://a/api/ankh/ws\",\"enabled\":true}");
                Eq(old.Enabled, true); Eq(old.AutoSelfTestOnStart, false);
            });
        }

        static void RegisterAutoSelfTest()
        {
            T("auto-selftest: picks Playback101, then Sim101, then any Sim*, never another account", () =>
            {
                Eq(AutoSelfTest.PickSimAccount(new[] { "LTP100K1", "Sim101", "Playback101" }), "Playback101");
                Eq(AutoSelfTest.PickSimAccount(new[] { "LTP100K1", "Sim102", "Sim101" }), "Sim101");
                Eq(AutoSelfTest.PickSimAccount(new[] { "LTP100K1", "Sim103" }), "Sim103");
                Eq(AutoSelfTest.PickSimAccount(new[] { "LTP100K1", "LucidSim" }), null);
                Eq(AutoSelfTest.PickSimAccount(new string[0]), null);
            });
            T("auto-selftest: ShouldRun only when enabled and the version is new", () =>
            {
                True(AutoSelfTest.ShouldRun(true, "0.2.0", "")); True(AutoSelfTest.ShouldRun(true, "0.2.0", "0.1.0"));
                True(!AutoSelfTest.ShouldRun(true, "0.2.0", "0.2.0")); True(!AutoSelfTest.ShouldRun(false, "0.2.0", "")); True(!AutoSelfTest.ShouldRun(true, "", ""));
            });
            T("auto-selftest: QuietNow = weekends and weekdays outside 06:00-17:00 ET", () =>
            {
                True(AutoSelfTest.QuietNow(new DateTime(2026, 12, 12, 10, 0, 0)));   // Saturday
                True(AutoSelfTest.QuietNow(new DateTime(2026, 12, 14, 5, 59, 0)));   // Monday 05:59
                True(!AutoSelfTest.QuietNow(new DateTime(2026, 12, 14, 6, 0, 0)));   // Monday 06:00
                True(!AutoSelfTest.QuietNow(new DateTime(2026, 12, 14, 16, 59, 0))); // Monday 16:59
                True(AutoSelfTest.QuietNow(new DateTime(2026, 12, 14, 17, 0, 0)));   // Monday 17:00
            });
            T("auto-selftest: market hours = skipped, link never touched, nothing sent", async () =>
            {
                var fb = new FakeBroker("LTP100K1", "Sim101"); string marked = null; int before = 0;
                var o = await AutoSelfTest.RunAsync(fb, c => fb.LastPrice, (a, id) => "OCO-1", s => { }, "0.2.0", v => marked = v, CancellationToken.None, 20, 100, null, 2000, () => before++, () => new DateTime(2026, 12, 14, 10, 0, 0));
                Eq(o, AutoSelfTestOutcome.Skipped); Eq(marked, null); Eq(before, 0); Eq(fb.PlaceCalls, 0);
            });
            T("auto-selftest: a real account with an open position = skipped, link never touched", async () =>
            {
                var fb = new FakeBroker("LTP100K1", "Sim101"); string marked = null; int before = 0;
                await fb.PlaceBracketAsync(new PlaceBracketRequest { Account = "LTP100K1", Contract = "MNQ 12-26", Action = "buy", Qty = 1, OrderType = "market", StopLoss = 19900m, TakeProfit = 20100m, ClOrdId = "live-1" });
                fb.PlaceCalls = 0;
                var o = await AutoSelfTest.RunAsync(fb, c => fb.LastPrice, (a, id) => "OCO-1", s => { }, "0.2.0", v => marked = v, CancellationToken.None, 20, 100, null, 2000, () => before++, () => new DateTime(2026, 12, 13, 10, 0, 0));
                Eq(o, AutoSelfTestOutcome.Skipped); Eq(marked, null); Eq(before, 0); Eq(fb.PlaceCalls, 0);
            });
            T("auto-selftest: roll week uses the older month when only it has a price", async () =>
            {
                var fb = new FakeBroker("Playback101"); var lines = new List<string>();
                Func<string, decimal?> px = c => c == "MNQ 12-26" ? (decimal?)fb.LastPrice : null;
                var o = await AutoSelfTest.RunAsync(fb, px, (a, id) => "OCO-1", lines.Add, "0.2.0", v => { }, CancellationToken.None, 20, 1000, () => new DateTime(2026, 12, 14, 23, 0, 0), 2000, null, () => new DateTime(2026, 12, 14, 18, 0, 0));
                Eq(o, AutoSelfTestOutcome.Passed); True(lines.Any(l => l.Contains("contract MNQ 12-26")), string.Join("\n", lines));
            });
            T("auto-selftest: runs on Sim101 only, records the version, reports PASS", async () =>
            {
                var fb = new FakeBroker("LTP100K1", "Sim101"); var lines = new List<string>(); string marked = null; int before = 0;
                var o = await AutoSelfTest.RunAsync(fb, c => fb.LastPrice, (a, id) => "OCO-1", lines.Add, "0.2.0", v => marked = v, CancellationToken.None, 50, 1000, null, 2000, () => before++, () => new DateTime(2026, 12, 13, 10, 0, 0));
                Eq(o, AutoSelfTestOutcome.Passed); Eq(marked, "0.2.0"); True(lines.Contains("RESULT: PASS")); Eq(before, 1);
                True(lines.Any(l => l.Contains("account Sim101"))); True(!lines.Any(l => l.Contains("LTP100K1")));
            });
            T("auto-selftest: no Sim account = skipped, nothing sent, version NOT recorded", async () =>
            {
                var fb = new FakeBroker("LTP100K1"); string marked = null;
                var o = await AutoSelfTest.RunAsync(fb, c => 20000m, null, s => { }, "0.2.0", v => marked = v, CancellationToken.None, 20, 100, null, 2000, null, () => new DateTime(2026, 12, 13, 10, 0, 0));
                Eq(o, AutoSelfTestOutcome.Skipped); Eq(marked, null);
                Eq(fb.PlaceCalls + fb.FlattenCalls + fb.CancelAllCalls + fb.ModifyCalls, 0);
            });
            T("auto-selftest: no price within the timeout = skipped, not recorded", async () =>
            {
                var fb = new FakeBroker("Sim101"); string marked = null;
                var o = await AutoSelfTest.RunAsync(fb, c => null, null, s => { }, "0.2.0", v => marked = v, CancellationToken.None, 20, 100, null, 2000, null, () => new DateTime(2026, 12, 13, 10, 0, 0));
                Eq(o, AutoSelfTestOutcome.Skipped); Eq(marked, null); Eq(fb.PlaceCalls, 0);
            });
            T("auto-selftest: waits for a late price, then runs", async () =>
            {
                var fb = new FakeBroker("Sim101"); int calls = 0; string marked = null;
                var o = await AutoSelfTest.RunAsync(fb, c => ++calls < 4 ? (decimal?)null : fb.LastPrice, (a, id) => "OCO-1", s => { }, "0.3.0", v => marked = v, CancellationToken.None, 20, 5000, null, 2000, null, () => new DateTime(2026, 12, 13, 10, 0, 0));
                Eq(o, AutoSelfTestOutcome.Passed); Eq(marked, "0.3.0");
            });
            T("auto-selftest: cancellation stops the wait without sending anything", async () =>
            {
                var fb = new FakeBroker("Sim101"); var cts = new CancellationTokenSource(); cts.CancelAfter(60);
                bool threw = false;
                try { await AutoSelfTest.RunAsync(fb, c => null, null, s => { }, "0.2.0", v => { }, cts.Token, 20, 60000, null, 2000, null, () => new DateTime(2026, 12, 13, 10, 0, 0)); }
                catch (OperationCanceledException) { threw = true; }
                True(threw); Eq(fb.PlaceCalls, 0);
            });
        }
    }
}
