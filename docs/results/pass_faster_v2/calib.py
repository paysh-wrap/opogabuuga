import sys, json
sys.path.insert(0, "/home/user/opogabuuga/docs/results/pass_faster_v2")
import final_local as F
for k in (150, 100):
    S = F.sim(k, True); e = S.evaluate(S.mk(**F.cfg(k, **F.BUILT[k])))
    print(k, {w: {x: (round(e[w][x], 1) if e[w][x] is not None else None) for x in ("pass", "p45", "p60", "med")} for w in ("ALL", "JUDGE")}, "n", e["ALL"]["n"], "profit", round(e["static"]["profit"]), flush=True)
