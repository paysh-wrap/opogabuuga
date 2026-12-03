# Pass faster v2 - research notes (2026-12-03, no code changes)
Constraint (user): eval pass probability >= 70% and per-trade win rate must not drop.
Scope done: WebSearch x2 + 1 fetch, 4 ideas sent to analyst a003490477a3eb04a (reply pending). last30days and yt-dlp NOT run (effort budget).
Rule conflict to verify: third-party guides (damnpropfirms, traderspost) say LucidPro EVAL has NO consistency rule (40%/35% is funded payout only). CLAUDE.md D138/D158 say eval 40% CONFIRMED from Lucid cards. Check Lucid help center; if no eval consistency, the 38% day stop could be dropped in EVAL = faster.
Sources: damnpropfirms.com/trading-guides/lucid-trading-consistency-rule-guide/ ; intercom.help/lucid-trading/en/articles/11404650 ; prop.ninjatrader.com/how-to-pass-prop-firm-evaluation/ ; investinglive.com (Take Profit Trader 3-day eval).
Third-party claims: LucidPro targets 1,250/3,000/6,000/9,000 (matches us); reset price 75-90 (25K) to 245-255 (150K), sources conflict; min 3 trading days.

## Update 2 - primary sources (support.lucidtrading.com), fetched 2026-12-03
- "LucidPro Evaluation Account" (article dated 2026-08-26): targets $1,250/$3,000/$6,000/$9,000 (25K..150K); Max Loss Limit $1,000/$2,000/$3,000/$4,500; DLL row "None"/$1,200/$1,800/$2,700 (25K..150K); benefit "Pass the evaluation in one trading day". Consistency, min days, reset: NOT mentioned.
- Search snippets of lucidtrading.com product pages/About: "Consistency Rule: None" for the eval, "One-day pass, no consistency rules" (50K product page itself returned 403, not read directly).
- "LucidPro Payouts" (updated 2026-10-21): "Your largest single-day profit must be no more than 40% of your total profit during the payout cycle" (resets after each payout). Funded/payout only. Payouts: no fixed window; first payout cap $1,000/$2,000/$2,500/$3,000; later $1,500/$2,500/$3,000/$3,500; min request $500.
- Funded DLL optional at purchase; LucidScale DLL = 60% of peak EOD profit (snippet of the DLL article).
- Conflict with repo: D138/D158 (eval consistency 40% CONFIRMED, 25K eval DLL $600) vs official text above (no eval consistency; 25K DLL None). User must re-check the plan cards the 40% came from (may be the LucidDaily/other plan). Not resolved by me.
## Tool status
- last30days ran (plan via --plan); Reddit/web empty; YouTube search found 8 videos but ALL transcript fetches failed ("Sign in to confirm you're not a bot"). I did not use cookies/circumvention. No transcripts, nothing saved in l30/.
- Sent analysts a003490477a3eb04a and a5fb912b63a2a5376 the codable ideas (no-eval-consistency regime, day lock 0.5x, cushion sizing, 25K DLL off); no replies had arrived at write time.

## Update 3 - analyst a003490477a3eb04a numbers (full tables: RESULTS.md, tables.md in this folder)
Metrics: pass % / p60 (share passing within 60 trading days), ALL era | JUDGE era (2024+). 25K/50K are proxies on the $100-stop stream.
- Day-lock 0.5x cap: 100K/150K/50K no change; 25K pass +0.5, p60 +0.9, median -1 day.
- Cushion-scaled CANDACE sizing: 150K pass 69.5-73.0 (below built row), 100K 57-62, 25K -5..-8, 50K pass -0.9: all rejected on pass.
- Event-day skip: not run (no calendar in repo). Taper to 1 micro: p60 roughly halves, rejected.
- No-eval-consistency regime (UNVERIFIED vs repo's 40%): pass ALL/JUDGE 150K 78.0/61.0, 100K 72.9/68.5, 50K 59.7/55.5, 25K 60.0/61.4; p45 150K 15.6, 100K 6.5, 50K 23.5, 25K 36.7; p60 150K 29.9, 100K 18.5, 50K 36.2, 25K 47.0. Beats base on every plan.
- 25K DLL off identical to DLL on. Win rates unchanged (NOISE 43.4%, CANDACE 39.7%).
- Takeaway: only 100K and 150K clear 70% pass (ALL era), and none gets p60 near 50% except 25K, which is under 70% pass.

## Correction (after background jobs finished)
- last30days DID save raw reports: l30/pass-lucid-trading-evaluation-fast-raw.md and l30/prop-firm-evaluation-pass-faster-futures-sizing-raw.md (my earlier "nothing saved in l30/" was wrong; I have not mined them).
- YouTube transcripts: still none (bot-block, no cookies used). Video search titles only (unverified, no numbers read): ydufpt2BwGE "How to Pass Lucid Trading Evaluations FAST"; gtc4JR99OUo "I Passed 5 Lucid Evals in 2 Days"; AAunWup5GSo "Lucid Pro fastest account type"; -9zoJMcq_UM "Pass a Lucid Flex account fast (3 days or less)"; J8JWgxLW674; _UK331sB5ws.
