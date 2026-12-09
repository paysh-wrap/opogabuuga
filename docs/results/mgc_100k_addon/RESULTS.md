# MGC add-on on Lucid Pro 100K fast pass: NOT RUN (blocked)

Status 2026-12-09: the backtest could not be run. No numbers exist; nothing here is a result.

- Databento (hist.databento.com) answers every request, even the free metadata call, with HTTP 403 `auth_account_locked`
  ("Your account has been locked for security reasons"). The proxy does inject the key; the account itself is locked at Databento.
- No cached MNQ.v.0 / MGC.v.0 1-minute data exists in this container (the earlier days.pkl / days12.pkl scratch files are gone),
  so the built 100K row (71.4 % / 87 d) cannot be reproduced either.
- Needed to continue: unlock the Databento account (or supply another 1m data source for MNQ.v.0 and MGC.v.0, 2019-05..2026-11).
  Then: pull data with docs/results/tools/dbchunks.py, rebuild days.pkl, reproduce the 100K row, run A (MNQ only) vs B (MNQ + MGC).
No app code, config or tests were changed.
