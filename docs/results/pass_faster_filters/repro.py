"""Reproduce built rows 150K 76.4/82d and 100K 71.4/87d (research only). Run from backend/: PYTHONPATH=. python3 repro.py"""
import sys, time
sys.path.insert(0, "/home/user/opogabuuga/docs/results/pass_faster_v2")
import final_local as F
for k in (150, 100):
    t = time.time(); S = F.sim(k, True); e = S.evaluate(S.mk(**F.cfg(k, **F.BUILT[k])))
    print(k, {w: {x: (round(e[w][x], 1) if e[w][x] is not None else None) for x in ("pass", "p45", "p60", "med", "n")} for w in ("ALL", "JUDGE", "PICK")}, round(time.time() - t), "s", flush=True)
