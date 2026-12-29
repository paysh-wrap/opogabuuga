Per-trade win rate (unchanged by sizing): NOISE $100 stop 43.4% (740 trades); CANDACE 39.7% (310 trades); late leg 50.5%.

## Anchors (pass % / P(<=45d) / P(<=60d) / median d / p75 d)
| plan | row | ALL | PICK 2021-23 | JUDGE 2024-26 | day-stop-hit share of passers |
|---|---|---|---|---|---|
| 150K | built | 74.1 / 13.2 / 25.8 / 81 / 191 | 72.5 / 16.0 / 32.0 / 67 / 110 | 57.0 / 11.1 / 20.9 / 71 / 183 | 59% |
| 150K | built + D166 late leg 4x | 70.5 / 19.7 / 31.8 / 64 / 142 | 73.1 / 25.1 / 37.8 / 59 / 96 | 47.8 / 15.4 / 27.1 / 57 / 75 | 34% |
| 100K | built | 71.6 / 5.1 / 14.6 / 88 / 128 | 69.1 / 7.3 / 16.4 / 80 / 104 | 65.9 / 3.4 / 13.2 / 90 / 126 | 25% |
| 100K | built + D166 late leg 2x | 70.4 / 13.2 / 26.9 / 69 / 107 | 72.9 / 14.9 / 26.9 / 74 / 97 | 55.8 / 11.9 / 26.8 / 62 / 81 | 12% |
| 50K | built (stop-100 equiv.) | 54.7 / 19.7 / 30.8 / 54 / 79 | 61.3 / 27.1 / 40.4 / 49 / 72 | 46.5 / 14.0 / 23.5 / 60 / 79 | 37% |
| 50K | built + D166 late leg 2x | 61.7 / 29.8 / 40.7 / 47 / 69 | 63.5 / 33.3 / 44.5 / 44 / 64 | 52.7 / 27.1 / 37.8 / 45 / 62 | 38% |
| 25K | built (stop-100 equiv.) | 53.2 / 27.1 / 37.7 / 45 / 66 | 54.9 / 34.5 / 46.4 / 40 / 52 | 49.6 / 21.3 / 31.0 / 49 / 72 | 51% |

## 150K  (3077 unique variants)
- core only (no late leg), tolerance 0 pt: PICK-feasible & faster 533; JUDGE-confirmed 0; top-20-by-PICK confirmed 0
    - top by PICK: `{"cb": [[2250, 1]], "cgrow": [1500, 6], "grow": [500.0, 6], "nb": [[2250, 2], [1500, 1]], "nc": 4}` -> PICK 72.5 / 17.1 / 33.1 / 66 / 132; JUDGE 41.3 / 11.2 / 21.2 / 60 / 76; ALL 66.9 / 13.8 / 26.4 / 72 / 153
- core only (no late leg), tolerance 3 pt: PICK-feasible & faster 803; JUDGE-confirmed 3; top-20-by-PICK confirmed 0
    - top by PICK: `{"N": 4, "cb": [[3375, 1]], "cgrow": [1500, 6], "grow": [500.0, 6], "nb": [[1350, 1]], "nc": 4}` -> PICK 71.6 / 16.9 / 34.4 / 63 / 114; JUDGE 51.1 / 12.9 / 22.9 / 66 / 95; ALL 71.7 / 14.7 / 27.9 / 77 / 136
- incl. late leg, tolerance 0 pt: PICK-feasible & faster 620; JUDGE-confirmed 0; top-20-by-PICK confirmed 0
    - top by PICK: `{"cb": [[2700, 4], [1500, 1]], "cgrow": [750, 7], "grow": [500.0, 6], "gsteps": [[1485, 1]], "nb": [[2250, 2], [1500, 1]], "ng": 6}` -> PICK 72.5 / 33.8 / 44.0 / 49 / 84; JUDGE 51.4 / 20.8 / 30.2 / 52 / 74; ALL 72.4 / 26.5 / 36.2 / 60 / 137
- incl. late leg, tolerance 3 pt: PICK-feasible & faster 926; JUDGE-confirmed 3; top-20-by-PICK confirmed 0
    - top by PICK: `{"cb": [[2700, 4], [1500, 1]], "cgrow": [750, 7], "grow": [500.0, 6], "gsteps": [[1485, 1]], "nb": [[2250, 2], [1500, 1]], "ng": 6}` -> PICK 72.5 / 33.8 / 44.0 / 49 / 84; JUDGE 51.4 / 20.8 / 30.2 / 52 / 74; ALL 72.4 / 26.5 / 36.2 / 60 / 137
- exhaustive JUDGE-aware (overfit upper bound, core only, pass >= anchor in JUDGE and ALL): 11 variants
    - `{"N": 4, "cb": [[2700, 4], [1500, 1]], "cgrow": [1500, 6], "grow": [500.0, 6], "nb": [[2250, 3], [1800, 1]]}` -> ALL 77.1 / 13.8 / 26.1 / 87 / 231; PICK 72.5 / 16.0 / 32.0 / 67 / 108; JUDGE 59.4 / 12.1 / 21.6 / 73 / 222
    - `{"cb": [[2700, 4], [1500, 1]], "cgrow": [1500, 6], "grow": [500.0, 6], "nb": [[2250, 3], [1800, 1]]}` -> ALL 77.1 / 13.8 / 26.1 / 87 / 231; PICK 72.5 / 16.0 / 32.0 / 67 / 108; JUDGE 59.4 / 12.1 / 21.6 / 73 / 222

## 100K  (1280 unique variants)
- core only (no late leg), tolerance 0 pt: PICK-feasible & faster 103; JUDGE-confirmed 0; top-20-by-PICK confirmed 0
    - top by PICK: `{"N": 5, "cb": [[2250, 3], [1800, 1]], "nb": [[1800, 4], [1200, 1]], "nc": 5, "taper": [0.1, 2]}` -> PICK 69.3 / 28.5 / 42.4 / 50 / 84; JUDGE 38.8 / 13.2 / 22.9 / 54 / 78; ALL 56.6 / 19.9 / 31.4 / 56 / 94
- core only (no late leg), tolerance 3 pt: PICK-feasible & faster 379; JUDGE-confirmed 4; top-20-by-PICK confirmed 0
    - top by PICK: `{"N": 5, "cb": [[2250, 3], [1800, 1]], "nb": [[1800, 4], [1200, 1]], "nc": 5, "taper": [0.1, 2]}` -> PICK 69.3 / 28.5 / 42.4 / 50 / 84; JUDGE 38.8 / 13.2 / 22.9 / 54 / 78; ALL 56.6 / 19.9 / 31.4 / 56 / 94
- incl. late leg, tolerance 0 pt: PICK-feasible & faster 181; JUDGE-confirmed 0; top-20-by-PICK confirmed 0
    - top by PICK: `{"N": 5, "cb": [[600, 2]], "gsteps": [[2250, 1]], "nb": [[1800, 4], [1200, 1]], "ng": 6, "taper": [0.1, 2]}` -> PICK 70.2 / 38.0 / 48.2 / 42 / 68; JUDGE 40.7 / 16.9 / 22.6 / 51 / 116; ALL 58.5 / 26.1 / 33.8 / 50 / 103
- incl. late leg, tolerance 3 pt: PICK-feasible & faster 484; JUDGE-confirmed 4; top-20-by-PICK confirmed 0
    - top by PICK: `{"N": 5, "cb": [[600, 2]], "gsteps": [[2250, 1]], "nb": [[1800, 4], [1200, 1]], "ng": 6, "taper": [0.1, 2]}` -> PICK 70.2 / 38.0 / 48.2 / 42 / 68; JUDGE 40.7 / 16.9 / 22.6 / 51 / 116; ALL 58.5 / 26.1 / 33.8 / 50 / 103
- exhaustive JUDGE-aware (overfit upper bound, core only, pass >= anchor in JUDGE and ALL): 14 variants
    - `{"cb": [[3000, 3], [900, 2]], "nb": [[1000, 2]], "nc": 4}` -> ALL 71.7 / 5.4 / 17.2 / 87 / 128; PICK 67.3 / 6.9 / 19.8 / 77 / 105; JUDGE 66.2 / 4.2 / 15.2 / 90 / 124
    - `{"cb": [[3000, 3], [450, 2]], "nb": [[1000, 2]], "nc": 4}` -> ALL 71.6 / 5.4 / 17.2 / 87 / 130; PICK 67.3 / 6.9 / 19.8 / 77 / 105; JUDGE 66.3 / 4.2 / 15.2 / 90 / 126

## 50K  (1424 unique variants)
- core only (no late leg), tolerance 0 pt: PICK-feasible & faster 397; JUDGE-confirmed 61; top-20-by-PICK confirmed 2
    - top by PICK: `{"N": 3, "cb": [[1500, 4], [600, 2]], "nb": [[800, 1]], "nc": 6}` -> PICK 62.2 / 40.5 / 50.0 / 34 / 53; JUDGE 41.0 / 22.9 / 29.8 / 41 / 63; ALL 51.5 / 30.6 / 38.6 / 38 / 61
- core only (no late leg), tolerance 3 pt: PICK-feasible & faster 491; JUDGE-confirmed 257; top-20-by-PICK confirmed 3
    - top by PICK: `{"N": 3, "cb": [[1500, 4], [600, 2]], "nb": [[800, 1]], "nc": 6}` -> PICK 62.2 / 40.5 / 50.0 / 34 / 53; JUDGE 41.0 / 22.9 / 29.8 / 41 / 63; ALL 51.5 / 30.6 / 38.6 / 38 / 61
- incl. late leg, tolerance 0 pt: PICK-feasible & faster 494; JUDGE-confirmed 157; top-20-by-PICK confirmed 20
    - top by PICK: `{"N": 3, "cb": [[1000, 3]], "gsteps": [[1000, 1]], "nb": [[1200, 2], [800, 1]], "ng": 2}` -> PICK 71.1 / 46.5 / 55.5 / 37 / 58; JUDGE 53.4 / 30.3 / 40.9 / 42 / 59; ALL 63.1 / 37.4 / 47.2 / 40 / 61
- incl. late leg, tolerance 3 pt: PICK-feasible & faster 601; JUDGE-confirmed 367; top-20-by-PICK confirmed 20
    - top by PICK: `{"N": 3, "cb": [[1000, 3]], "gsteps": [[1000, 1]], "nb": [[1200, 2], [800, 1]], "ng": 2}` -> PICK 71.1 / 46.5 / 55.5 / 37 / 58; JUDGE 53.4 / 30.3 / 40.9 / 42 / 59; ALL 63.1 / 37.4 / 47.2 / 40 / 61
- exhaustive JUDGE-aware (overfit upper bound, core only, pass >= anchor in JUDGE and ALL): 384 variants
    - `{"N": 3, "cb": [[1000, 3]], "nb": [[667, 1]], "nc": 5, "nfront": [0.5, 2, 1]}` -> ALL 54.8 / 28.3 / 38.7 / 44 / 63; PICK 58.5 / 34.2 / 45.6 / 41 / 56; JUDGE 47.3 / 23.7 / 33.4 / 45 / 62
    - `{"N": 3, "cb": [[1000, 3]], "nb": [[667, 1]], "nc": 5, "nfront": [0.25, 2, 1], "taper": [0.1, 1]}` -> ALL 54.9 / 20.7 / 33.4 / 53 / 74; PICK 60.2 / 24.2 / 39.6 / 50 / 70; JUDGE 47.9 / 18.0 / 28.5 / 54 / 74

## 25K  (469 unique variants)
- core only (no late leg), tolerance 0 pt: PICK-feasible & faster 35; JUDGE-confirmed 0; top-20-by-PICK confirmed 0
    - top by PICK: `{"cb": [[333, 1]], "dlock": 0.3}` -> PICK 55.5 / 35.6 / 48.0 / 39 / 50; JUDGE 50.1 / 22.1 / 32.4 / 49 / 69; ALL 53.8 / 28.0 / 39.2 / 44 / 63
- core only (no late leg), tolerance 3 pt: PICK-feasible & faster 133; JUDGE-confirmed 6; top-20-by-PICK confirmed 0
    - top by PICK: `{"cb": [[400, 1]], "nc": 4}` -> PICK 53.1 / 43.5 / 52.9 / 29 / 42; JUDGE 39.2 / 20.4 / 28.8 / 44 / 61; ALL 46.6 / 30.4 / 39.3 / 36 / 51
- incl. late leg, tolerance 0 pt: PICK-feasible & faster 56; JUDGE-confirmed 1; top-20-by-PICK confirmed 1
    - top by PICK: `{"cb": [[333, 1]], "dlock": 0.3, "ng": 1}` -> PICK 55.3 / 42.0 / 52.7 / 32 / 45; JUDGE 49.0 / 33.0 / 42.6 / 38 / 49; ALL 53.8 / 36.9 / 47.9 / 35 / 49
- incl. late leg, tolerance 3 pt: PICK-feasible & faster 169; JUDGE-confirmed 15; top-20-by-PICK confirmed 2
    - top by PICK: `{"cb": [[400, 1]], "nc": 4}` -> PICK 53.1 / 43.5 / 52.9 / 29 / 42; JUDGE 39.2 / 20.4 / 28.8 / 44 / 61; ALL 46.6 / 30.4 / 39.3 / 36 / 51
- exhaustive JUDGE-aware (overfit upper bound, core only, pass >= anchor in JUDGE and ALL): 26 variants
    - `{"N": 2, "cb": [[333, 1]], "dlock": 0.3, "nb": [[1000, 1]]}` -> ALL 54.0 / 28.0 / 39.0 / 45 / 63; PICK 56.5 / 36.5 / 45.6 / 37 / 52; JUDGE 49.6 / 21.3 / 33.8 / 50 / 65
    - `{"N": 2, "cb": [[333, 1]], "dlall": true, "dlock": 0.3, "nb": [[1000, 1]]}` -> ALL 54.0 / 27.8 / 38.7 / 45 / 63; PICK 56.5 / 36.2 / 44.9 / 37 / 56; JUDGE 49.6 / 21.3 / 33.8 / 50 / 65
