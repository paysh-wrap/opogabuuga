# Pass faster v2: synthesis (2026-12-03)

**Question (user):** pass the Lucid Pro evals within 45–60 trading days and keep the pass rate at 70% or higher.
**User decision:** "My cards are right". Keep 40% EVAL consistency (38% day stop) and the $600 25K eval DLL as built.

## Verdict: no app change. The goal can't be reached with the current edges.

Four agents worked on this: two analysts, a statistician and a researcher. No lever beat the built fast-pass row on held-out 2024–26 data at an equal or higher pass rate.
- Sizing analyst: 6,250 sizing and brake variants tried.
- Analyst 1: 94 lever variants, including stagger, reset policy, plan choice and day lock.
- All sims ran on the per-trade streams (days.pkl is gone, Databento was declined). Built 150K and 100K rows reproduce exactly.

| plan | built pass % | P(pass ≤60 d) | P(pass ≤45 d) | median days |
|---|---|---|---|---|
| 150K | 76.4 (2024+: 58) | 25.9 | ~13 | 82 |
| 100K | 71.4 (2024+: 66) | 14.9 | ~5 | 87 |
| 50K | 66.3 | — | — | — |
| 25K | 61.8 | — | — | 56.5 |

The 50K and 25K "—" cells were not measured: they need a $75-stop NOISE stream that is not in the repo, and the $100-stop proxy only gives the direction.

- **Speed trades against pass rate on every plan.** At pass ≥70%, P(pass ≤60 d) is about 15–27% and P(pass ≤45 d) about 5–13%.
  - A median of about 60 days only appears at 62–66% pass.
  - P(≤60 d) ≥ 50% only appears at 50–58% pass (statistician).
- **The bigger-size configs that won on 2021–23 lost 15–27 points of pass rate on 2024–26.** None of the 533 (150K) and 103 (100K) faster PICK variants held up. The small D161–D163 fine-tuning steps are within noise.
- **Rejected levers:**
  - CANDACE cushion growth, band shifts, +1 micro, taper near target: each lowers pass rate.
  - Late-day leg: −5 to −10 points of pass in 2024+.
  - Day lock: no change on 50K/100K/150K. On 25K/50K the gain is +0.8 to +1.6 points P(≤60 d), which fails the acceptance gate (needs at least +3 with CI lower bound > 0).
  - Reset policy: an immediate restart is already optimal.
- **Built rows are less robust than they look.** 150K pass is 76.4% with CI [61, 94]. 100K is 71.4% with CI [55, 93], which is a coin flip against 70%.
- **Staggering 3 evals 10 days apart** improves the chance that ONE of them passes within 60 days by about 2–7 points, at 3× the fees. It is a purchasing choice, not app logic.
- **No-eval-consistency scenario** (official Lucid page): 150K would reach 78% pass and 30% within 60 days, which is still far from the goal. The user chose to keep the rule, so this scenario is recorded only.
- **Per-trade win rate is unchanged by every lever:** NOISE 43.4% (740 trades), CANDACE 39.7% (310 trades). Reaching 45–60 days at ≥70% pass needs a stronger edge, not new sizing.

## What could move it (needs new data or new edges, none approved)
1. A new entry edge with a higher win rate or expectancy, validated on held-out data.
2. Fresh data (2026-11 onward, or a ≥60-session paper run) to confirm anything. The 2024–26 window is now used up for these families.
3. Acceptance test for any future proposal: STATISTICIAN.md §Acceptance test.

Files: RESULTS.md, tables.md (analyst 1) · sizing_search/RESULTS.md (sizing) · STATISTICIAN.md · RESEARCH.md.
