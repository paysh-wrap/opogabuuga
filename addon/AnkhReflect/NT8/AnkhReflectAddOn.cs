// AnkhReflect, part 2 of 2: the NinjaScript AddOn entry point, the menu item (New -> AnkhReflect) and a small settings
// window. Order logic: NtBroker.cs. Protocol: Core/*.cs. VERIFY: comments mark NinjaScript names to confirm on compile.
using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Threading;
using NinjaTrader.Gui;
using NinjaTrader.Gui.Tools;
using NinjaTrader.NinjaScript;
using AnkhReflect.Core;

namespace NinjaTrader.NinjaScript.AddOns
{
    /// <summary>Owns the single relay connection. Runs while the toggle is on; restarts when settings are saved.</summary>
    public sealed class AnkhController
    {
        public static readonly AnkhController Instance = new AnkhController();
        public const string Version = "0.2.0";

        readonly object _gate = new object();
        CancellationTokenSource _cts;
        RelayClient _relay;
        NtBroker _broker;
        public string Status = "Off";
        public event Action StatusChanged;

        public bool Running { get { return _cts != null; } }

        bool _autoStarted;      // once per NinjaTrader process
        CancellationTokenSource _autoCts;

        /// <summary>autoSelfTestOnStart: on the first start of a NEW add-on version run the Sim self-test once (Sim accounts only).
        /// Runs on a worker thread, never blocks NinjaTrader startup, waits for a Sim account + MNQ price, records the version only
        /// when a run really happened. The Paytience link is switched off for the run (so Paytience never sees test fills) and
        /// re-applied afterwards. VERIFY on PC: Account/Instrument access from a worker thread (same as the settings window button).</summary>
        void StartAutoSelfTest(AnkhSettings s)
        {
            if (_autoStarted || !AutoSelfTest.ShouldRun(s.AutoSelfTestOnStart, Version, s.SelfTestedVersion)) return;
            _autoStarted = true;
            _autoCts = new CancellationTokenSource();
            CancellationToken ct = _autoCts.Token;
            Task.Run(async () =>
            {
                bool linkOff = false; // set only once the test really switched the Paytience link off
                var lines = new List<string>();
                Action<string> report = line => { lock (lines) lines.Add(line); Log(line); };
                NtBroker broker = null;
                try
                {
                    await Task.Delay(20000, ct); // let NinjaTrader finish starting and the data feed connect
                    broker = new NtBroker(Log);
                    Action<string> mark = v =>
                    {
                        AnkhSettings cur = AnkhSettings.Load(); cur.SelfTestedVersion = v; cur.Save();
                    };
                    // The link goes off only once a run is certain; AutoSelfTest.RunAsync skips without touching anything otherwise.
                    var outcome = await AutoSelfTest.RunAsync(broker, broker.LastPrice, broker.OcoOf, report, Version, mark, ct, 5000, 600000, null, 10000, () => { linkOff = true; Stop(); });
                    if (outcome != AutoSelfTestOutcome.Skipped)
                    {
                        string file = Path.Combine(NinjaTrader.Core.Globals.UserDataDir, "AnkhReflect-selftest-" + DateTime.Now.ToString("yyyy-MM-dd-HHmmss") + ".txt");
                        try { lock (lines) File.WriteAllLines(file, lines.ToArray(), Encoding.UTF8); Log("Self-test report written to " + file); } catch (Exception ex) { Log("Could not write the self-test report: " + ex.Message); }
                    }
                }
                catch (OperationCanceledException) { }
                catch (Exception ex) { Log("AUTO-SELFTEST STOPPED  " + ex.GetType().Name + ": " + ex.Message); }
                finally
                {
                    // ALWAYS bring the Paytience link back if the test took it away (also after an exception or a cancel).
                    if (broker != null) broker.ReleaseMarketData();
                    if (linkOff) { try { Apply(); } catch (Exception ex2) { Log("Could not reconnect the Paytience link: " + ex2.Message); } }
                }
            });
        }

        public void Log(string msg)
        {
            // Never pass the token here. Output tab + a plain log file for support.
            string line = DateTime.Now.ToString("HH:mm:ss") + " AnkhReflect: " + msg;
            try { NinjaTrader.Code.Output.Process(line, PrintTo.OutputTab1); } catch (Exception) { } // VERIFY: Output.Process(string, PrintTo)
            try
            {
                Directory.CreateDirectory(AnkhSettings.Dir);
                File.AppendAllText(Path.Combine(AnkhSettings.Dir, "ankhreflect.log"), DateTime.Now.ToString("s") + " " + msg + Environment.NewLine, Encoding.UTF8);
            }
            catch (Exception) { }
        }

        void SetStatus(string s)
        {
            Status = s;
            Action h = StatusChanged;
            if (h != null) { try { h(); } catch (Exception) { } }
        }

        /// <summary>Applies the saved settings: connects if enabled and complete, otherwise stays off and says why.</summary>
        public void Apply()
        {
            lock (_gate)
            {
                StopLocked();
                AnkhSettings s = AnkhSettings.Load();
                if (!s.Enabled) { SetStatus("Off (toggle is off)"); return; }
                string secret = s.GetSecret();
                if (secret == null) { SetStatus("Off: no pairing secret saved (or it was saved by another Windows user). Open settings."); return; }
                Uri url;
                if (!Uri.TryCreate(s.ServerUrl, UriKind.Absolute, out url)) { SetStatus("Off: server URL is not valid. Open settings."); return; }
                try
                {
                    _broker = new NtBroker(Log);
                    var disp = new CommandDispatcher(_broker, null, null, s.Limits());
                    var opt = new RelayOptions { Url = url, Token = secret, Version = Version };
                    _relay = new RelayClient(opt, _broker, disp, Log);   // refuses ws:// to non-local hosts
                    _relay.StatusChanged += (st, text) => SetStatus(text);
                    _cts = new CancellationTokenSource();
                    CancellationToken ct = _cts.Token;
                    RelayClient r = _relay;
                    Task.Run(() => r.RunAsync(ct));
                    SetStatus("Starting ...");
                    StartAutoSelfTest(s);
                }
                catch (Exception ex) { _cts = null; SetStatus("Off: " + ex.Message); }
            }
        }

        public void Stop()
        {
            lock (_gate) { StopLocked(); SetStatus("Off"); }
        }

        void StopLocked()
        {
            if (_cts != null) { _cts.Cancel(); _cts = null; }
            if (_broker != null) _broker.ReleaseMarketData();
            _relay = null; _broker = null;
        }
    }

    public class AnkhReflectAddOn : AddOnBase
    {
        NTMenuItem _menuItem;
        NTMenuItem _parent;
        AnkhSettingsWindow _window;

        protected override void OnStateChange()
        {
            if (State == State.SetDefaults)
            {
                Name = "AnkhReflect";
                Description = "Order bridge from Paytience to the account NinjaTrader is logged into.";
            }
            else if (State == State.Active)
            {
                // VERIFY: AddOnBase reaches State.Active on startup (as in NinjaTrader's AddOn examples).
                AnkhController.Instance.Apply();
            }
            else if (State == State.Terminated)
            {
                AnkhController.Instance.Stop();
            }
        }

        protected override void OnWindowCreated(Window window)
        {
            // Pattern from NinjaTrader's AddOn examples: add an item to the Control Center "New" menu.
            ControlCenter cc = window as ControlCenter;
            if (cc == null) return;
            _parent = cc.FindFirst("ControlCenterMenuItemNew") as NTMenuItem; // VERIFY: name of the "New" menu item
            if (_parent == null) return;
            _menuItem = new NTMenuItem { Header = "AnkhReflect", Style = Application.Current.TryFindResource("MainMenuItem") as Style };
            _menuItem.Click += OnMenuClick;
            _parent.Items.Add(_menuItem);
        }

        protected override void OnWindowDestroyed(Window window)
        {
            if (window is ControlCenter && _parent != null && _menuItem != null)
            {
                _menuItem.Click -= OnMenuClick;
                _parent.Items.Remove(_menuItem);
                _menuItem = null;
            }
        }

        void OnMenuClick(object sender, RoutedEventArgs e)
        {
            if (_window != null && _window.IsLoaded) { _window.Activate(); return; }
            _window = new AnkhSettingsWindow();
            _window.Show();
        }
    }

    /// <summary>Server URL, pairing secret (write-only: shown as "saved", stored with DPAPI) and the on/off toggle.</summary>
    public sealed class AnkhSettingsWindow : Window
    {
        readonly TextBox _url = new TextBox();
        readonly PasswordBox _secret = new PasswordBox();
        readonly CheckBox _enabled = new CheckBox { Content = "Enabled (connect to Paytience while NinjaTrader runs)" };
        readonly TextBox _allowed = new TextBox();
        readonly TextBox _maxPerDay = new TextBox { Width = 60, HorizontalAlignment = HorizontalAlignment.Left };
        readonly TextBlock _status = new TextBlock { TextWrapping = TextWrapping.Wrap };
        readonly TextBlock _secretHint = new TextBlock { TextWrapping = TextWrapping.Wrap, Opacity = 0.8 };
        readonly TextBlock _msg = new TextBlock { TextWrapping = TextWrapping.Wrap };
        readonly TextBox _refPrice = new TextBox { Width = 90 };
        readonly Button _selfTest = new Button { Content = "Self-test (Sim101 / Playback101 only)", Margin = new Thickness(0, 12, 0, 0), Padding = new Thickness(10, 4, 10, 4) };
        readonly TextBox _selfLog = new TextBox { IsReadOnly = true, Height = 220, VerticalScrollBarVisibility = ScrollBarVisibility.Auto, FontFamily = new System.Windows.Media.FontFamily("Consolas"), TextWrapping = TextWrapping.NoWrap, HorizontalScrollBarVisibility = ScrollBarVisibility.Auto };
        AnkhSettings _s;
        Action _hook;

        public AnkhSettingsWindow()
        {
            Title = "AnkhReflect settings";
            Width = 620; SizeToContent = SizeToContent.Height; ResizeMode = ResizeMode.NoResize;
            WindowStartupLocation = WindowStartupLocation.CenterScreen;
            var p = new StackPanel { Margin = new Thickness(14) };
            p.Children.Add(new TextBlock { Text = "Paytience server URL (wss://your-domain/api/ankh/ws)" });
            p.Children.Add(_url);
            p.Children.Add(new TextBlock { Text = "Pairing secret (at least 32 characters, same as on the Paytience Connections page)", Margin = new Thickness(0, 10, 0, 0) });
            p.Children.Add(_secret);
            p.Children.Add(_secretHint);
            _enabled.Margin = new Thickness(0, 10, 0, 0);
            p.Children.Add(_enabled);
            p.Children.Add(new TextBlock { Text = "Allowed accounts (comma separated; empty = all accounts)", Margin = new Thickness(0, 10, 0, 0) });
            p.Children.Add(_allowed);
            p.Children.Add(new TextBlock { Text = "Max new orders per account per day (0 = no cap; flatten/cancel are never blocked)", Margin = new Thickness(0, 10, 0, 0) });
            p.Children.Add(_maxPerDay);
            var save = new Button { Content = "Save and apply", Margin = new Thickness(0, 12, 0, 0), Padding = new Thickness(10, 4, 10, 4) };
            save.Click += OnSave;
            p.Children.Add(save);
            p.Children.Add(_msg);
            _selfTest.Click += OnSelfTest;
            p.Children.Add(_selfTest);
            var rp = new StackPanel { Orientation = Orientation.Horizontal, Margin = new Thickness(0, 6, 0, 0) };
            rp.Children.Add(new TextBlock { Text = "Reference price (only if there is no market data): ", VerticalAlignment = VerticalAlignment.Center });
            rp.Children.Add(_refPrice);
            p.Children.Add(rp);
            p.Children.Add(_selfLog);
            p.Children.Add(new TextBlock { Text = "Status", FontWeight = FontWeights.Bold, Margin = new Thickness(0, 12, 0, 0) });
            p.Children.Add(_status);
            Content = p;

            _s = AnkhSettings.Load();
            _url.Text = _s.ServerUrl;
            _enabled.IsChecked = _s.Enabled;
            _allowed.Text = string.Join(", ", _s.AllowedAccounts.ToArray());
            _maxPerDay.Text = _s.MaxOrdersPerAccountPerDay.ToString();
            _secretHint.Text = _s.HasSecret ? "A secret is saved (encrypted for this Windows user). Leave empty to keep it." : "No secret saved yet.";
            _hook = () => Dispatcher.BeginInvoke(new Action(ShowStatus));
            AnkhController.Instance.StatusChanged += _hook;
            Closed += (s, e) => AnkhController.Instance.StatusChanged -= _hook;
            ShowStatus();
        }

        /// <summary>A4 one-click test on a NinjaTrader SIM account. Stops the Paytience link first so Paytience never sees the test fills.</summary>
        async void OnSelfTest(object sender, RoutedEventArgs e)
        {
            decimal? refPx = null;
            if (_refPrice.Text.Trim().Length > 0)
            {
                decimal v;
                if (!decimal.TryParse(_refPrice.Text.Trim(), System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out v) || v <= 0)
                { _msg.Text = "Reference price is not a number."; return; }
                refPx = v;
            }
            _selfTest.IsEnabled = false;
            _selfLog.Text = "";
            AnkhController.Instance.Stop(); // the self-test uses its own broker object; keep the Paytience link off meanwhile
            var lines = new System.Collections.Generic.List<string>();
            Action<string> report = line =>
            {
                lock (lines) lines.Add(line);
                Dispatcher.BeginInvoke(new Action(() => { _selfLog.AppendText(line + Environment.NewLine); _selfLog.ScrollToEnd(); }));
            };
            string file = Path.Combine(NinjaTrader.Core.Globals.UserDataDir, "AnkhReflect-selftest-" + DateTime.Now.ToString("yyyy-MM-dd-HHmmss") + ".txt");
            bool ok = false;
            try
            {
                ok = await Task.Run(async () =>
                {
                    var broker = new NtBroker(AnkhController.Instance.Log);
                    // Only Sim accounts: Playback101 when the Playback connection is up (it carries the prices there), else Sim101,
                    // else the first account starting with "Sim". Anything else is refused by the runner too.
                    string acct = null;
                    foreach (string n in broker.AccountNames()) if (string.Equals(n, "Playback101", StringComparison.OrdinalIgnoreCase)) acct = n;
                    if (acct == null)
                    foreach (string n in broker.AccountNames()) if (string.Equals(n, "Sim101", StringComparison.OrdinalIgnoreCase)) acct = n;
                    if (acct == null) foreach (string n in broker.AccountNames()) if (SelfTestRunner.AccountAllowed(n)) { acct = n; break; }
                    if (acct == null) { report("REFUSED  no Sim account found in NinjaTrader (connect Simulated Data Feed / Playback first)."); return false; }
                    var runner = new SelfTestRunner(broker, broker.LastPrice, broker.OcoOf, report);
                    return await runner.RunAsync(acct, refPx);
                });
            }
            catch (Exception ex) { report("STOPPED  " + ex.GetType().Name + ": " + ex.Message); }
            string summary = ok ? "RESULT: PASS" : "RESULT: FAIL (see above)";
            report(summary);
            try { lock (lines) File.WriteAllLines(file, lines.ToArray(), Encoding.UTF8); report("Report written to " + file); }
            catch (Exception ex) { report("Could not write the report file: " + ex.Message); }
            _msg.Text = summary + ". The Paytience link is off: click Save and apply to reconnect.";
            _selfTest.IsEnabled = true;
        }

        void ShowStatus() { _status.Text = AnkhController.Instance.Status; }

        void OnSave(object sender, RoutedEventArgs e)
        {
            string url = _url.Text.Trim();
            Uri u;
            if (!Uri.TryCreate(url, UriKind.Absolute, out u) || !(u.Scheme == "wss" || (u.Scheme == "ws" && u.IsLoopback)))
            { _msg.Text = "The URL must start with wss:// (ws:// only for localhost tests)."; return; }
            string typed = _secret.Password;
            if (typed.Length > 0 && typed.Length < 32) { _msg.Text = "The pairing secret must be at least 32 characters."; return; }
            if (typed.Length == 0 && !_s.HasSecret && _enabled.IsChecked == true) { _msg.Text = "Enter the pairing secret first."; return; }
            int maxPerDay;
            if (!int.TryParse(_maxPerDay.Text.Trim().Length == 0 ? "0" : _maxPerDay.Text.Trim(), out maxPerDay) || maxPerDay < 0 || maxPerDay > 99999)
            { _msg.Text = "Max orders per day must be a whole number (0 = no cap)."; return; }
            try
            {
                var allowed = new List<string>();
                foreach (string part in _allowed.Text.Split(',')) { string t = part.Trim(); if (t.Length > 0) allowed.Add(t); }
                _s.AllowedAccounts = allowed;
                _s.MaxOrdersPerAccountPerDay = maxPerDay;
                _s.ServerUrl = url;
                _s.Enabled = _enabled.IsChecked == true;
                if (typed.Length > 0) _s.SetSecret(typed);
                _s.Save();
                _secret.Password = "";
                _secretHint.Text = "A secret is saved (encrypted for this Windows user). Leave empty to keep it.";
                _msg.Text = "Saved.";
                AnkhController.Instance.Apply();
            }
            catch (Exception ex) { _msg.Text = "Could not save: " + ex.Message; }
        }
    }
}
