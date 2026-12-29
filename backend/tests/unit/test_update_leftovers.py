"""D261: nothing the app starts may keep _internal locked, or the in-app update rolls back (2026-12-29)."""

from __future__ import annotations

import ast
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

import app as app_pkg
from app import updater


def test_every_child_that_outlives_a_call_gets_its_own_folder():
    root, bad, seen = Path(app_pkg.__file__).parent, [], 0
    for f in root.rglob("*.py"):
        for n in ast.walk(ast.parse(f.read_text("utf-8"))):
            if isinstance(n, ast.Call) and getattr(n.func, "attr", "") in ("Popen", "create_subprocess_exec"):
                seen += 1
                if not any(k.arg == "cwd" for k in n.keywords):
                    bad.append(f"{f.name}:{n.lineno}")
    assert seen >= 8 and bad == []


def test_leftovers_are_closed_after_the_app_exits_and_before_the_move(tmp_path):
    s = updater.updater_script(tmp_path / "It's 100% App", tmp_path / "n", tmp_path / "old", tmp_path / "up", 1)
    line = next(x for x in s.splitlines() if x.startswith("powershell"))
    assert "It''s 100%% App" in line and line.count(chr(34)) == 4
    assert s.index(":exited") < s.index(line) < s.index(":moveint")


@pytest.mark.skipif(os.name != "nt", reason="Windows updater")
def test_leftover_helper_is_closed_and_others_are_not(tmp_path):
    app_dir = tmp_path / "My App"
    (app_dir / "_internal").mkdir(parents=True)
    script = app_dir / "_internal" / "helper.py"
    script.write_text("import time; time.sleep(120)", encoding="utf-8")
    other = tmp_path / "other.py"
    other.write_text("import time; time.sleep(120)", encoding="utf-8")
    left = subprocess.Popen([sys.executable, str(script)], cwd=app_dir / "_internal")
    keep = subprocess.Popen([sys.executable, str(other)], cwd=tmp_path)
    try:
        time.sleep(1)
        bat = tmp_path / "t.bat"
        bat.write_text("@echo off\r\n" + updater.stop_leftovers(app_dir) + "\r\n", encoding=updater.script_encoding())
        subprocess.run(["cmd", "/c", str(bat)], timeout=90, check=False)
        left.wait(timeout=15)
        assert keep.poll() is None
        (app_dir / "_internal").rename(app_dir / "moved")
    finally:
        for p in (left, keep):
            p.kill()
