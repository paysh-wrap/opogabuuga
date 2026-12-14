"""Fake Install-AnkhReflect.ps1 speaking the STEP/RESULT contract (tests only). argv: mode, script, args..."""

import os
import sys
import time

mode, args = sys.argv[1], sys.argv[3:]
secret = os.environ.get("ANKH_SECRET", "")
print("STEP 1 find-nt INFO looking for NinjaTrader", flush=True)
if mode == "exit2":
    print("RESULT FAIL NinjaTrader 8 not found", flush=True)
    sys.exit(2)
if mode == "sleep":
    time.sleep(30)
ok = (
    len(secret) >= 32
    and secret not in " ".join(sys.argv)
    and args[args.index("-SecretFromEnv") + 1] == "ANKH_SECRET"
    and args[args.index("-ServerUrl") + 1].startswith(("ws://127.0.0.1:", "wss://"))
    and "-NonInteractive" in args
    and "PAYTIENCE_MASTER_KEY" not in os.environ
)
print("STEP 2 connect WAIT waiting for the add-on", flush=True)
if mode == "leak":
    print(f"STEP 2 connect PASS token={secret}", flush=True)
if mode == "fail" or not ok:
    print("STEP 2 connect FAIL add-on did not connect", flush=True)
    print("RESULT FAIL self-test failed", flush=True)
    sys.exit(1)
print("STEP 2 connect PASS connected", flush=True)
print("RESULT PASS all good", flush=True)
