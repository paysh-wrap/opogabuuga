# PyInstaller spec — Paytience CLIENT build (Plan 2): a thin launcher ONLY.
# Bundles just the launcher, icon, version stamp and client settings file — no server code, no strategy logic,
# no web assets. Same output name as the full build so Update replaces an existing install (forced downgrade).
from pathlib import Path

ROOT = Path(SPECPATH).parent
datas = []
if (ROOT / "desktop" / "version.json").exists():  # written by the workflow (commit + build time + channel)
    datas.append((str(ROOT / "desktop" / "version.json"), "desktop"))
if (ROOT / "desktop" / "client.json").exists():  # server_url injected at build time
    datas.append((str(ROOT / "desktop" / "client.json"), "."))

a = Analysis([str(ROOT / "desktop" / "paytience_client.py")], pathex=[], datas=datas, hiddenimports=[])
pyz = PYZ(a.pure)
_icon = str(ROOT / "desktop" / "paytience.ico") if (ROOT / "desktop" / "paytience.ico").exists() else None
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Paytience", console=True, icon=_icon)
coll = COLLECT(exe, a.binaries, a.datas, name="Paytience")
