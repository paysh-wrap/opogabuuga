# AnkhReflect NinjaTrader 8 add-on (D194, phase A3)

Connects OUT from NinjaTrader 8 to Paytience (`ws://127.0.0.1:<port>/api/ankh/ws` when Paytience runs on the same PC, else `wss://<your-domain>/api/ankh/ws`) and carries out Paytience's commands on the
Tradovate account NinjaTrader is logged into. No port is opened on your PC. Protocol: `docs/ANKHREFLECT_SPEC.md` (binding).
Clean-room: NinjaTrader's public NinjaScript docs + our spec only. No CrossTrade code.

Accounts stay **PAPER** in Paytience until phase A4 passes. This add-on does not change that.

## Layout
| Folder | What | Where it runs |
|---|---|---|
| `Core/` | Plain C#, no NinjaTrader references: JSON, contract mapping, `IBroker`, `CommandDispatcher`, `RelayClient`. Targets `net48` + `net8.0`, C# 7.3. | inside NT8 and in tests |
| `NT8/` | `NtBroker.cs` (order layer on the NinjaScript Account API, DPAPI settings) and `AnkhReflectAddOn.cs` (AddOn entry, menu, settings window). | only inside NinjaTrader 8 |
| `setup/` | `Install-AnkhReflect.ps1` + `Setup-AnkhReflect.cmd` (one-run installer/test driver), `Test-Install.ps1`, `settings.sample.json`. | Windows PC |
| `Tests/` | 66 tests with a `FakeBroker` (own tiny runner, no NuGet test packages). | here / CI |
| `interop/` | The real Paytience backend + the real Python adapter against the C# Core. One command. | here / CI |
| `NT8check/` | Compiles `NT8/*.cs` against hand-written stubs (syntax and typing only). | here |

## Tests (any machine with the .NET 8 SDK)
```
dotnet run --project addon/AnkhReflect/Tests          # unit tests (JSON, contract map, dispatcher, relay client)
bash addon/AnkhReflect/interop/run.sh                 # interop against the real backend (needs the repo .venv)
dotnet build addon/AnkhReflect/NT8check               # compile check of the NinjaTrader layer against stubs
```

## Install in NinjaTrader 8 (Windows)
1. Close nothing: NinjaTrader can stay open. Find the folder `Documents\NinjaTrader 8\bin\Custom\AddOns\`.
2. Create `AnkhReflect` inside it and copy **all** files from `Core\*.cs` and `NT8\*.cs` into it (flat, source files).
   (Tools -> Import -> NinjaScript Add-On needs a packaged zip; build one with Tools -> Export -> NinjaScript Add-On after the first successful compile if you want to move it to another PC.)
3. (No reference needed since D237: DPAPI goes through crypt32.dll.) Open the NinjaScript Editor (New -> NinjaScript Editor).
4. Press **F5** (compile). Fix anything listed in "Verify inside NinjaTrader" below if the compiler complains; the layer was written without access to NinjaTrader.
5. In the Control Center open **New -> AnkhReflect**.

## A4 one-click test (Windows, Sim only): run `setup\Setup-AnkhReflect.cmd` (D237)
Double-click `setup\Setup-AnkhReflect.cmd` (no admin needed, safe to re-run). It asks for the Paytience address and the pairing secret
(paste one, or let it generate one and show it once), copies the add-on, writes `settings.json` (DPAPI-encrypted secret, `enabled=true`,
`autoSelfTestOnStart=true`), tells you to restart NinjaTrader, then waits and checks: compile (`NinjaTrader.Custom.dll`), the log line
"Connected to Paytience", and the automatic Sim self-test result file. At the end it prints a PASS/FAIL table and writes a redacted
diagnostics zip to the Desktop (no secrets, no `settings.json`). Unattended form (used by the Paytience desktop app):
`powershell -ExecutionPolicy Bypass -File setup\Install-AnkhReflect.ps1 -NonInteractive -ServerUrl wss://host/api/ankh/ws -SecretFromEnv ANKH_PAIRING_SECRET`
with machine-readable `STEP <n> <name> <PASS|FAIL|INFO|WAIT> <msg>` / `RESULT <PASS|FAIL> <msg>` lines, exit 0 / 1 / 2 (2 = NinjaTrader not found or never started once).
Extra switches: `-DryRun` (write nothing), `-NtRoot <path>`, `-NoWait`, `-RerunSelfTest`.

What you still do yourself, inside NinjaTrader: log in to the Tradovate/Lucid connection (typed there only) and connect **Simulated Data Feed** (or Playback) so a Sim account has MNQ prices. The self-test then runs by itself once per new add-on version, on `Playback101`/`Sim101`/another `Sim*` account only, and refuses anything else (`SelfTestRunner.AccountAllowed`). It skips (and tries again next start) when there is no Sim account, no price, or the Sim account is not flat. It never blocks NinjaTrader's startup (worker thread) and switches the Paytience link off while it runs, then reconnects.
No System.Security reference is needed any more: DPAPI is called through `crypt32.dll` (P/Invoke), so nothing in NinjaTrader's project files is edited.
Manual way (without the installer): `install.ps1` copies the sources only; then F5 in the NinjaScript Editor and use New -> AnkhReflect -> **Self-test (Sim101 only)**; the steps are the same as below.
Steps of the self-test (MNQ front month, 1 micro): snapshot, market bracket (stop 40 / target 80 pts) with OCO check, stop moved to 30 pts, cancel_all keeps both protectives, flatten, far limit bracket + cancel entry, second bracket refused while a position exists, SellShort bracket, flatten. Any FAIL stops the test and flattens the Sim account. Result file: `Documents\NinjaTrader 8\AnkhReflect-selftest-<date>.txt` (send it back).
If the NinjaTrader Connections > Configure button never shows up on a new install: `TROUBLESHOOTING.md`.
Owner decision D236 (2026-12-14): the AnkhReflect-only "stay PAPER until the add-on passes the Sim tests" wait is removed. The general Live-Readiness Checklist, the Settings live toggle and the typed "I ACCEPT LIVE RISK" are unchanged.

## Settings
- **Server URL**: same PC as NinjaTrader (preferred): `ws://127.0.0.1:<port>/api/ankh/ws` (no tunnel, lowest latency).
  Different PC: `wss://<your-domain>/api/ankh/ws`. (`ws://` is accepted only for localhost.)
- **Pairing secret**: at least 32 random characters, the same one you saved on the Paytience **Connections -> AnkhReflect** card.
  Stored encrypted with Windows DPAPI (current Windows user) in `Documents\NinjaTrader 8\AnkhReflect\settings.json`; never plain text, never logged. The field is write-only: empty = keep the saved one.
- **Enabled** toggle: connect while NinjaTrader runs. Off = no connection at all.
- **Allowed accounts** (`allowedAccounts` in `settings.json`, comma separated in the window): a `place_bracket` for an account that is not on a NON-EMPTY list is refused (`ok:false, unknown:false`, nothing sent to NinjaTrader; Paytience treats it as an order failure). **Empty = all accounts = the old behaviour.**
- **Max orders per account per day** (`maxOrdersPerAccountPerDay`): the (N+1)th `place_bracket` for one account on the same PC-local day is refused the same way. **0 = no cap = the old behaviour.** Only orders that passed validation are counted; the count resets at local midnight and on restart.
- These two limits apply to new entries only. `flatten`, `cancel_all`, `cancel_order` and `modify_stop` are never blocked by them. The per-order quantity limit (100) is unchanged.
- The status line shows why it is not connected. Close codes **4401** (wrong secret), **4403** (Paytience has no secret saved) and **4409** (another add-on already connected) stop reconnecting on purpose; right after its own drop, a 4409 is retried 10 times 2 s apart first (Paytience may still hold the dead socket). **4410** means Paytience swapped in a newer connection from this same add-on: it reconnects. Everything else reconnects with backoff (1 s up to 30 s).
- Log: NinjaTrader Output tab 1 and `Documents\NinjaTrader 8\AnkhReflect\ankhreflect.log`.

## Test on NinjaTrader Sim accounts first
1. Connect NinjaTrader to **Sim101** (or the Playback/Sim connection). Do not log in to the Lucid account yet.
2. In Paytience save the same secret on the Connections page. Enable the add-on. Status must read "Connected to Paytience" and Paytience shows "AnkhReflect connected".
3. Wrong-secret check: change one character in the add-on, save: status shows the 4401 message and it stays stopped. Fix it.
4. Watch NinjaTrader's Orders and Executions tabs while testing each command from Paytience (or the adapter): snapshot, a 1-contract MNQ market bracket, a stop move to break even, cancel of an unfilled limit entry, flatten.
   Check each of these in NinjaTrader itself: the entry fills, **then** a stop and a target appear sharing one OCO, the stop price really changes, the protective orders cannot be cancelled one by one, flatten leaves no orders.
5. Pull the network cable (or disable the adapter) for 20 s while trading by hand on Sim: after it reconnects Paytience must show the fills from the gap (history replay).
6. Only then log in to the Lucid Tradovate account. Stage stays PAPER in Paytience (A4 and A5 come next).

## Behaviour you should know
- **Bracket approach**: stop and target are created up front but **submitted only after the entry fills**, as an OCO pair (a stop sent before a long entry fills would open a short on a flat account). If either protective order is rejected or cannot be submitted, the account is flattened immediately and Paytience is told `unknown:true` so it reconciles.
- All orders are sent with `OrderEntry.Automated` (never disguised as manual).
- Order ids are names `AR-<clOrdId>-E|S|T`. A repeated `clOrdId` is refused, so a replay cannot double a position.
- A mutation is never retried by the add-on. A command whose reply was lost in a disconnect is not re-run; Paytience treats it as unconfirmed and reconciles.
- `cancel_order` only cancels an unfilled entry; protective orders (our stop/target, any stop, anything reducing the position) are refused.
- Health: the add-on answers Paytience's 5 s `ping` with `pong` (same `t`), aborts and reconnects after 15 s with no frame received once Paytience has pinged on that connection (dead-socket watchdog; off with an older app), and spreads reconnect backoff by ±20 %. 4401/4403/4409 still stop it for good.
- Contract mapping: `MNQZ6` -> `MNQ 12-26` (month codes F G H J K M N Q U V X Z; one-digit year resolves to the nearest year from last year onward).

## Verify inside NinjaTrader (cannot be proven here)
Each is marked `VERIFY:` in `NT8/*.cs`:
- `Account.All` lockable; `Account.Orders` / `Positions` / `Executions` lockable collections; `Account.Connection.Status == ConnectionStatus.Connected`.
- `Account.CreateOrder(...)` signature incl. the `OrderEntry` argument (older 8.0.x builds lack it) and `NinjaTrader.Core.Globals.MaxDate`.
- `Account.Submit / Change / Cancel / Flatten(ICollection<Instrument>)` signatures; `Order.StopPriceChanged` + `Change` moves a stop; `Flatten` also cancels working orders.
- `OrderAction.BuyToCover` / `SellShort` names; `OrderState` members; `OrderEventArgs.Filled` / `.Error`.
- `ExecutionEventArgs.ExecutionId / Price / Quantity / Time` (else read them from `e.Execution`); NinjaTrader execution times are local time.
- `Account.Get(AccountItem.NetLiquidation | UnrealizedProfitLoss, Currency.UsDollar)`: NetLiquidation includes unrealized P&L (Paytience computes balance = netLiq - openPnl).
- `AccountItemUpdate` event; `Instrument.GetInstrument("MNQ 12-26")`; `MasterInstrument.RoundToTickSize`.
- `NinjaTrader.Core.Globals.UserDataDir`; `NinjaTrader.Code.Output.Process`; menu names `ControlCenterMenuItemNew`, style `MainMenuItem`; `AddOnBase` reaching `State.Active`.
- The order ids: our orders are found by `Order.Name`; confirm names survive in `Account.Orders` until fully filled.
- After a NinjaTrader restart the add-on only sees executions of the current session; Paytience's restart recovery does the rest.
