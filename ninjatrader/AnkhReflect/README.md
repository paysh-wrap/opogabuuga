# AnkhReflect add-on for NinjaTrader 8 (A3)

This is the bridge that lets Paytience place and read orders on your Lucid Tradovate accounts through
NinjaTrader 8. It connects **out** to the Paytience server — nothing listens on your PC, and your broker
login never leaves NinjaTrader.

It must be compiled and run **inside NinjaTrader on your Windows PC** (there is no NinjaTrader in the Paytience
repo/CI, so it could not be compiled or tested there). Expect a short compile-fix pass the first time — a few
NinjaTrader API calls are marked `«VERIFY»` in the code; the NinjaScript Editor will underline any that differ
on your NinjaTrader version, and they are small, local fixes.

## 1. Install

1. Open NinjaTrader 8 → **New → NinjaScript Editor**.
2. In the Editor's left tree, right-click **AddOns → New AddOn** (or Import). Easiest: right-click **AddOns →
   Add → existing file** and point at `AnkhReflectAddOn.cs`, OR create a new AddOn named `AnkhReflect` and paste
   the contents of `AnkhReflectAddOn.cs` into it.
3. Press **F5** (Compile). Fix any `«VERIFY»` lines the compiler flags (see the list below). Compile until clean.
4. Restart NinjaTrader (the add-on starts when NinjaTrader loads).

## 2. Configure the connection

On first run the add-on writes a template config and stops. Edit:

```
%USERPROFILE%\Documents\NinjaTrader 8\AnkhReflect\config.json
```

```json
{
  "serverUrl": "wss://YOUR-SERVER/api/ankh/ws",
  "token": "the same 32+ char pairing secret you saved on the Paytience Connections page"
}
```

- `serverUrl` — your Paytience server, `wss://.../api/ankh/ws` (use `wss://`, not `ws://`).
- `token` — identical to the AnkhReflect pairing secret saved on the Paytience **Connections** page.

Restart NinjaTrader after editing. Watch **NinjaScript Output** (New → NinjaScript Output) for
`AnkhReflect connected`.

## 3. Sim test (A4 — do this before anything live)

Do all of this on NinjaTrader **Sim/Playback or a demo Tradovate account**, never a funded one, until it is solid.

1. **Connect / accounts:** start NinjaTrader logged into a Sim account. Confirm Paytience shows AnkhReflect
   connected and your account(s) appear. (Paytience: Connections / Risk → "AnkhReflect add-on connected".)
2. **Snapshot / P&L:** confirm balance and open P&L update in Paytience at least every few seconds.
3. **Place a bracket (paper/sim):** have Paytience place one small bracket; confirm in NinjaTrader you see the
   entry fill, then a stop + target as an OCO pair, and that Paytience shows the three order ids.
4. **Modify stop:** trigger a stop move (e.g. to break-even) from Paytience; confirm the stop price changes in
   NinjaTrader and Paytience's snapshot reflects it.
5. **Target/stop fill → OCO:** let the target (or stop) fill; confirm the sibling order cancels (OCO) and the
   position goes flat.
6. **Flatten + cancel-all:** confirm these clear orders and positions.
7. **Lost connection:** kill the socket (close/reopen NinjaTrader, or drop Wi‑Fi briefly). Confirm the add-on
   reconnects, resends `hello` + `history`, and no fill is double-booked and none from the gap is lost.
8. **Restart Paytience:** confirm it reconciles from the first `history` batch without rebooking old fills.

Only after all of the above are clean does AnkhReflect count toward the Live-Readiness Checklist. Going live
also still requires the full checklist in Paytience (Settings toggle + typed "I ACCEPT LIVE RISK" + clean paper
sessions + external-positions attestation). This add-on does not weaken any of that.

## `«VERIFY»` points (fix if the compiler flags them on your NinjaTrader version)

- `a.Get(AccountItem.NetLiquidation / UnrealizedProfitLoss, Currency.UsDollar)` — exact `AccountItem` names.
- `OrderState` values treated as "working" (`Working/Accepted/Submitted/TriggerPending`).
- Opening a short: `OrderAction.Sell` vs `OrderAction.SellShort` for your account type.
- `acct.CreateOrder(...)` argument order/overload, and `acct.Submit / Change / Cancel / Flatten` signatures.
- Changing a stop: the `StopPriceChanged` property name before `acct.Change(...)`.
- `Instrument.GetInstrument(contract)` — the exact contract string Paytience sends (e.g. `MNQ 03-26`).
- `Execution` fields: `ExecutionId`, `Price`, `Quantity`, `Time`, `Order.Name`.

Report any that need changing and I'll adjust the code.

## Safety notes
- Only ONE add-on may be connected to the server at a time (a second is refused, close 4409).
- `cancel_order` refuses to cancel a protective (stop/target) order — only an unfilled entry.
- A dropped socket makes Paytience treat the broker as not connected and fail new orders closed; the add-on keeps
  reconnecting. Nothing is ever resent blind.
