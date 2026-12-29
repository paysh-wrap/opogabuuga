import sys, json, numpy as np, time
sys.path.insert(0, "/home/user/opogabuuga/docs/results/pass_faster_v2")
import final_local as F
rng = np.random.default_rng(7)
res = {}
for k in (150, 100):
    t = time.time()
    S = F.sim(k, True); e = S.evaluate(S.mk(**F.cfg(k, **F.BUILT[k]))); r = e["_roll"]
    out, ses = r["out"], r["ses"]; L = len(out); P = S.OUT_PASS; J0 = S.J0
    np.save(f"/tmp/claude-0/-home-user-opogabuuga/2141f22a-894c-5095-8dca-b9bb8d2d2550/scratchpad/stat/out{k}.npy", np.vstack([out, ses]))
    print(k, "ALL", {x: round(e["ALL"][x],1) for x in ("pass","p60","med")}, "J0", J0, "L", L, "t", round(time.time()-t), flush=True)
