# AnkhReflect / NinjaTrader 8 troubleshooting

## "On a new NinjaTrader 8 the Connections > Configure (data feed) button never shows up"

Honest status: this was researched on 2026-12-14 from NinjaTrader's public support forum and help guide. The forum pages could be
**searched** but their full text could **not** be fetched from the build container (redirect/404), so the statements below rest on
search-result summaries of staff/user replies. Nothing here could be tried on a real NinjaTrader (no Windows in the build container).
"Confirmed by sources" means a NinjaTrader staff or user reply says so; "Guess" means plausible but no source says it for this symptom.

### Confirmed by the sources
1. **Multi-provider is off (most likely cause on 8.1.x).** Staff replies on fresh installs: *Tools > Options > General*, tick
   **Multi-provider**, click OK, restart NinjaTrader; then *Connections > Configure* works. When it is off the "add new" option is
   disabled/greyed (tooltip points to the checkbox). A reinstall alone did not fix it in one thread. It is not the paid "Multi-Broker" add-on.
   - https://forum.ninjatrader.com/forum/ninjatrader-8/platform-technical-support-aa/1334674-new-install-connections-menu-does-not-offer-configure
   - https://forum.ninjatrader.com/forum/ninjatrader-8/platform-technical-support-aa/1340169-how-do-you-enable-multi-provider-mode
   - https://forum.ninjatrader.com/forum/ninjatrader-8/platform-technical-support-aa/1334031-connections-problem
   - https://forum.ninjatrader.com/forum/ninjatrader-8/platform-technical-support-aa/1253368-new-version-missing-license-key-and-connection-configure-options
   - https://forum.ninjatrader.com/forum/ninjatrader-8/platform-technical-support-aa/1260976-nt8-latest-release-8-1-1-7-unable-to-configure-a-new-connection-log-on-question
   - https://forum.ninjatrader.com/forum/ninjatrader-8/platform-technical-support-aa/1290515-nt-8-1-2-1-re-install-unable-to-configure-connections
2. **The Connections menu only lists what your license allows.** NinjaTrader's help guide: the menu shows only connections you are authorized to
   use per your license key. So a missing connection type can be a license/login state, not a bug.
   - https://ninjatrader.com/fr/support/helpGuides/nt8/connections_menu.htm (also https://forum.ninjatrader.com/forum/ninjatrader-8/platform-technical-support-aa/1251188-connections-are-hidden-in-latest-ninjatrader)
3. **Licensing servers blocked** (firewall/security software) was suspected in one thread; staff suggested resetting DNS first
   (https://forum.ninjatrader.com/forum/ninjatrader-8/platform-technical-support-aa/1260976-nt8-latest-release-8-1-1-7-unable-to-configure-a-new-connection-log-on-question).
4. **Windows stranded off screen after a monitor change.** Staff: close NinjaTrader, delete `Documents\NinjaTrader 8\workspaces\_Workspaces.xml`
   (only that index file), start again; keep separate saved workspaces with/without external monitors; uninstall "ghost" monitors in Device Manager;
   "Always on top" for the Control Center was also tried by staff.
   - https://forum.ninjatrader.com/forum/ninjatrader-8/platform-technical-support-aa/98762-windows-stuck-off-screen
   - https://forum.ninjatrader.com/forum/ninjatrader-8/platform-technical-support-aa/1234640-restoring-nt8-windows-at-multiple-monitors
   - https://forum.ninjatrader.com/forum/ninjatrader-8/platform-technical-support-aa/1145724-what-is-the-recommended-way-to-restart-start-nt8-when-the-number-of-monitors-changed
5. **Support wants logs:** Control Center > Help > Email Support with the log and trace option (same threads).

### Guesses (no source found for this exact symptom; try only after the above)
- A first-run license/login/setup window hidden behind other windows (Alt+Tab, taskbar, other monitor) so the Control Center never gets focus.
- Changed Windows scaling (DPI) or display layout leaving the Control Center off screen or tiny (the sources only cover monitor changes, not DPI).
- A damaged `db` or `workspaces` folder (the `_Workspaces.xml` deletion in item 4 is the only sourced variant of this).
- Missing/broken .NET Framework 4.8 (NinjaTrader 8 needs it; no source tied it to this symptom).
- Elevated ("Run as administrator") vs normal start giving a different Documents folder/profile. Run it as your normal user.
- Control Center window too small so the menu bar is clipped: maximise it / drag it larger.

### Step by step (in this order)
1. Alt+Tab and look at the taskbar for any NinjaTrader window (license, login, "Welcome"). Finish it. Make sure the PC can reach the internet (licensing).
2. In the Control Center: **Tools > Options > General**, tick **Multi-provider**, OK, then **File > Exit** and start NinjaTrader again. Open **Connections**: **Configure** should be there. (If even the Tools menu is missing, go to step 4.)
3. If the Control Center is not visible at all: close NinjaTrader completely (Task Manager: no `NinjaTrader.exe`), delete `Documents\NinjaTrader 8\workspaces\_Workspaces.xml`, start again. Try with only one monitor and 100% scaling once to rule out layout/DPI.
4. Windows Defender/firewall/VPN: allow NinjaTrader; if the license check is the problem try `ipconfig /flushdns`.
5. Still nothing: do NOT reinstall blindly (one thread says it did not help). Send the screenshots below.

### What to send if it still fails
- A full-screen screenshot of the whole desktop (all monitors) with NinjaTrader started, showing the Control Center (or that there is none).
- A screenshot of **Tools > Options > General** with Multi-provider visible, and of the open **Connections** menu.
- The NinjaTrader version (Help > About) and the diagnostics zip the installer wrote to the Desktop (it contains no secrets).
- From `Documents\NinjaTrader 8\log` the newest `log.<date>.txt` file.

## The add-on does not compile / does not appear
- The installer step 8 waits for `NinjaTrader.Custom.dll` to be rebuilt with the AnkhReflect types. If it times out: in NinjaTrader open **New > NinjaScript Editor**, press **F5**, and read the error list (send a screenshot).
- No `System.Security` reference is needed any more (DPAPI via `crypt32.dll`). If an old compile error mentions `System.Security`, you have an old copy: run the installer again.
  NinjaTrader owns `NinjaTrader.Custom.csproj` and rewrites it on every compile, so references are never edited by hand or by the installer
  (forum: https://forum.ninjatrader.com/forum/ninjatrader-8/indicator-development/1077307-cannot-access-class-synchronizedkeyedcollection-in-ninjatrader-editor ,
  https://forum.ninjatrader.com/forum/ninjatrader-8/indicator-development/1078753-ninjatrader-vendor-cs-automatically-removed-from-ninjatrader-custom-csproj ;
  staff mention the editor's right-click **References...** for DLLs and `Config.xml` for framework assemblies, but warn that hand edits can break an installation. Not used here.)
- A leftover backup folder inside `bin\Custom` would clash; the installer keeps backups outside it (`Documents\NinjaTrader 8\AnkhReflect.bak-*`).
