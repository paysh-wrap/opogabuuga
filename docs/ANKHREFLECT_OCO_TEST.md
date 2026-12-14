# AnkhReflect: does a stop stay behind if NinjaTrader closes? (Sim test)

**Only on Sim101. Only in the evening or on a weekend. Never on a real or Lucid account.**

## Why
NinjaTrader links your stop and your target on your PC ("OCO"). When the target fills, NinjaTrader cancels the stop.
If NinjaTrader is closed at that moment, the stop may stay working at the broker, on an account that is already flat.
This test shows whether that happens, and that Paytience cleans it up when the add-on comes back.

## What you need
- NinjaTrader open, logged in, with the Sim101 account and a chart of MNQ.
- Paytience running, AnkhReflect connected (green), Sim101 allowed.

## Steps
1. In NinjaTrader, open Control Center → Orders tab and Positions tab, so you can see them.
2. Place a small test trade on Sim101 from Paytience (1 micro MNQ). Pick a target very close to the price
   (a few ticks) and a stop far away, so the target fills quickly.
3. Check the Orders tab: you see two working orders named `AR-…-S` (stop) and `AR-…-T` (target).
4. Close NinjaTrader completely **before** the target fills (File → Exit). Wait until the price passes your target.
   (If the market is closed, use the Sim "Playback" connection instead and play past the target.)
5. Open NinjaTrader again and log in.
6. Before Paytience does anything, look at the Orders tab:
   - **No `AR-…-S` order left** → NinjaTrader cleaned up by itself. Write down "OCO OK".
   - **`AR-…-S` still working, Positions shows flat** → this is the problem we are guarding against.
7. Within about a minute of the add-on reconnecting, Paytience checks again:
   - It cancels any `AR-…-S` or `AR-…-T` order on an account that is flat for that instrument.
   - You get a red (error) notification, also in Discord, naming the account and the orders it cancelled.
   - If a cancel fails, the notification says "NOT cancelled" — then cancel it yourself in NinjaTrader.
8. Check the Orders tab once more: nothing named `AR-` is left working on Sim101.

## What Paytience never does here
- It never touches an order you placed by hand (only names that start with `AR-`).
- It never touches an account that still holds a position in that instrument.
- It never resumes a paused account and never re-sends an order.

## Tell us
Send the result of step 6 ("OCO OK" or "stop stayed") and a screenshot of the notification from step 7.
