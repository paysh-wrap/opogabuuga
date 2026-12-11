"""D234: launch-time TradingAgents updater (branch 0.7.x tip), with a faked git/pip/venv runner."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from app.bias import ta_updater as u

TIP = "9fa1196fffbc" + "a" * 28
OLD = "3e44faafa042" + "b" * 28


class Fake:
    """Records every call; simulates git / venv / pip / smoke check."""

    def __init__(self, win=False, tip=TIP, smoke="0.7.1", fail=None, net=True):
        self.calls: list[tuple[list[str], dict[str, str]]] = []
        self.win, self.tip, self.smoke, self.fail, self.net = win, tip, smoke, fail, net

    def __call__(self, cmd, env, cwd, timeout):
        self.calls.append((cmd, env))
        if self.fail and self.fail in " ".join(cmd):
            return 1, "boom " + self.fail
        if cmd[0] == "git" and "ls-remote" in cmd:
            if not self.net:
                raise subprocess.TimeoutExpired(cmd, timeout)
            return 0, f"{self.tip}\trefs/heads/0.7.x\n"
        if cmd[0] == "git" and "rev-parse" in cmd:
            return 0, self.tip + "\n"
        if cmd[0] == "git":
            return 0, ""
        if cmd[:3] == [sys.executable, "-m", "venv"]:
            py = u.venv_python(Path(cmd[3]), self.win)
            py.parent.mkdir(parents=True)
            py.write_text("py")
            return 0, ""
        if "pip" in cmd:
            return 0, ""
        if "-I" in cmd:
            return 0, "warn\n" + json.dumps({"version": self.smoke, "propagate": True})
        raise AssertionError(cmd)


def _paths(tmp_path):
    return tmp_path / ".venv-ta", tmp_path / "vendor" / "TradingAgents"


def _install(tmp_path, fake, **kw):
    venv, vendor = _paths(tmp_path)
    return u.update(venv, vendor, runner=fake, win=fake.win, use_git=True, log=lambda *_: None, **kw)


def _seed(tmp_path, commit, win=False):
    venv, _ = _paths(tmp_path)
    py = u.venv_python(venv, win)
    py.parent.mkdir(parents=True)
    py.write_text("old")
    (venv / u.MARKER_NAME).write_text(commit)


def test_tip_resolution_parses_ls_remote():
    assert u.resolve_tip("0.7.x", u.REPO_URL, Fake()) == TIP
    with pytest.raises(u.UpdateError, match="not found"):
        u.resolve_tip("0.7.x", u.REPO_URL, lambda *a: (0, "deadbeef\trefs/heads/other\n"))
    with pytest.raises(u.UpdateError, match="ls-remote failed"):
        u.resolve_tip("0.7.x", u.REPO_URL, lambda *a: (128, "fatal"))


def test_fresh_install_swaps_and_writes_marker_and_status(tmp_path):
    f = Fake()
    st = _install(tmp_path, f, reference_version="0.7.1")
    venv, _ = _paths(tmp_path)
    assert st["last_error"] is None and st["installed_commit"] == TIP and st["installed_version"] == "0.7.1"
    assert u.read_marker(venv) == TIP and u.installed_commit(u.venv_python(venv, False)) == TIP
    assert not (tmp_path / ".venv-ta.staging").exists() and not (tmp_path / ".venv-ta.old").exists()
    assert u.read_status(tmp_path / u.STATUS_NAME)["latest_commit"] == TIP
    assert u.status_path_for(u.venv_python(venv, False)) == tmp_path / u.STATUS_NAME


def test_same_commit_does_no_work(tmp_path):
    _seed(tmp_path, TIP)
    f = Fake()
    st = _install(tmp_path, f)
    assert st["last_error"] is None and st["installed_commit"] == TIP
    assert len(f.calls) == 1 and "ls-remote" in f.calls[0][0]


def test_new_commit_replaces_old_venv(tmp_path):
    _seed(tmp_path, OLD)
    st = _install(tmp_path, Fake())
    venv, _ = _paths(tmp_path)
    assert st["installed_commit"] == TIP and u.read_marker(venv) == TIP
    assert (venv / "bin" / "python").read_text() == "py"  # the staging venv, not the old one
    assert not (tmp_path / ".venv-ta.old").exists()


def test_network_failure_continues_with_error_status(tmp_path):
    _seed(tmp_path, OLD)
    st = _install(tmp_path, Fake(net=False))
    venv, _ = _paths(tmp_path)
    assert st["last_error"] and "TimeoutExpired" in st["last_error"]
    assert u.read_marker(venv) == OLD and (venv / "bin" / "python").read_text() == "old"
    assert u.read_status(tmp_path / u.STATUS_NAME)["last_error"] == st["last_error"]


def test_git_missing_is_tolerated(tmp_path):
    def no_git(cmd, env, cwd, timeout):
        raise FileNotFoundError("git")

    st = u.update(*_paths(tmp_path), runner=no_git, use_git=True, log=lambda *_: None)
    assert "FileNotFoundError" in st["last_error"] and st["installed_commit"] is None


@pytest.mark.parametrize("fail", ["pip", "fetch", "checkout"])
def test_install_step_failure_swaps_nothing(tmp_path, fail):
    _seed(tmp_path, OLD)
    st = _install(tmp_path, Fake(fail=fail))
    venv, _ = _paths(tmp_path)
    assert st["last_error"] and fail in st["last_error"]
    assert u.read_marker(venv) == OLD and (venv / "bin" / "python").read_text() == "old"
    assert not (tmp_path / ".venv-ta.staging").exists()


def test_smoke_failure_swaps_nothing(tmp_path):
    _seed(tmp_path, OLD)
    st = _install(tmp_path, Fake(fail="-I"))
    venv, _ = _paths(tmp_path)
    assert "smoke check failed" in st["last_error"] and u.read_marker(venv) == OLD


def test_smoke_without_propagate_or_garbage_is_rejected(tmp_path):
    def r(out):
        return lambda *a: (0, out)

    with pytest.raises(u.UpdateError, match="propagate missing"):
        u.smoke(Path("x"), r(json.dumps({"version": "1.0.2", "propagate": False})))
    with pytest.raises(u.UpdateError, match="no readable result"):
        u.smoke(Path("x"), r("nonsense"))
    with pytest.raises(u.UpdateError, match="no readable result"):
        u.smoke(Path("x"), r(""))


def test_version_off_the_tracked_line_is_not_installed(tmp_path):
    _seed(tmp_path, OLD)
    st = _install(tmp_path, Fake(smoke="1.0.2"), reference_version="0.7.1")
    venv, _ = _paths(tmp_path)
    assert "not on the 0.7.1 line" in st["last_error"] and u.read_marker(venv) == OLD


def test_post_swap_failure_restores_previous_venv(tmp_path):
    _seed(tmp_path, OLD)
    calls = {"n": 0}
    base = Fake()

    def runner(cmd, env, cwd, timeout):
        if "-I" in cmd:
            calls["n"] += 1
            if calls["n"] == 2:  # the check at the final location
                return 1, "relocation broke it"
        return base(cmd, env, cwd, timeout)

    venv, vendor = _paths(tmp_path)
    st = u.update(venv, vendor, runner=runner, win=False, use_git=True, log=lambda *_: None)
    assert "smoke check failed" in st["last_error"]
    assert u.read_marker(venv) == OLD and (venv / "bin" / "python").read_text() == "old"
    assert not (tmp_path / ".venv-ta.old").exists()


def test_swap_oserror_restores(tmp_path, monkeypatch):
    _seed(tmp_path, OLD)
    real = u.os.replace
    n = {"i": 0}

    def flaky(a, b):
        n["i"] += 1
        if n["i"] == 2:  # staging -> venv
            raise PermissionError("locked")
        return real(a, b)

    monkeypatch.setattr(u.os, "replace", flaky)
    st = _install(tmp_path, Fake())
    venv, _ = _paths(tmp_path)
    assert "could not swap" in st["last_error"] and u.read_marker(venv) == OLD


def test_fetched_commit_mismatch_is_rejected(tmp_path):
    f = Fake()
    orig = f.__call__

    def runner(cmd, env, cwd, timeout):
        if cmd[0] == "git" and "rev-parse" in cmd:
            return 0, "c" * 40
        return orig(cmd, env, cwd, timeout)

    venv, vendor = _paths(tmp_path)
    st = u.update(venv, vendor, runner=runner, win=False, use_git=True, log=lambda *_: None)
    assert "not the expected" in st["last_error"]


def test_pip_and_smoke_run_with_scrubbed_env(tmp_path, monkeypatch):
    monkeypatch.setenv("PAYTIENCE_MASTER_KEY", "secret-master")
    monkeypatch.setenv("PAYTIENCE_WEBHOOK_SECRET", "secret-hook")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-x")
    monkeypatch.setenv("PATH", "/usr/bin")
    monkeypatch.setenv("HTTPS_PROXY", "http://p:1")
    f = Fake()
    _install(tmp_path, f)
    assert len(f.calls) >= 7
    for _cmd, env in f.calls:
        assert not any(k.startswith("PAYTIENCE_") or k.endswith("_API_KEY") for k in env)
        assert env["PATH"] == "/usr/bin" and env["HTTPS_PROXY"] == "http://p:1"


def test_scrubbed_env_allowlist_and_extra():
    src = {"Path": "p", "SYSTEMROOT": "C:\\W", "LC_ALL": "C", "PAYTIENCE_X": "1", "FOO_API_KEY": "k", "RANDOM": "r"}
    out = u.scrubbed_env(src, {"DASHSCOPE_API_KEY": "run-key"})
    assert out == {
        "Path": "p",
        "SYSTEMROOT": "C:\\W",
        "LC_ALL": "C",
        "DASHSCOPE_API_KEY": "run-key",
        "GIT_TERMINAL_PROMPT": "0",  # never wait for a credential prompt
        "GCM_INTERACTIVE": "never",
    }


def test_python_path_windows_vs_posix(tmp_path):
    assert u.venv_python(tmp_path, True) == tmp_path / "Scripts" / "python.exe"
    assert u.venv_python(tmp_path, False) == tmp_path / "bin" / "python"
    f = Fake(win=True)
    st = _install(tmp_path, f)
    venv, _ = _paths(tmp_path)
    assert st["last_error"] is None and (venv / "Scripts" / "python.exe").exists()


def test_custom_builders_are_used(tmp_path):
    seen = []

    def venv_cmd(p):
        seen.append("venv")
        return [sys.executable, "-m", "venv", str(p)]

    def pip_cmd(vpy, src):
        seen.append("pip")
        return [str(vpy), "-m", "pip", "install", str(src)]

    st = _install(tmp_path, Fake(), venv_cmd=venv_cmd, pip_cmd=pip_cmd)
    assert st["last_error"] is None and seen == ["venv", "pip"]


def test_corrupt_marker_and_status_mean_not_installed(tmp_path):
    venv, _ = _paths(tmp_path)
    py = u.venv_python(venv, False)
    py.parent.mkdir(parents=True)
    py.write_text("old")
    (venv / u.MARKER_NAME).write_text("not-a-sha")
    (tmp_path / u.STATUS_NAME).write_text("{broken")
    assert u.read_marker(venv) is None and u.read_status(tmp_path / u.STATUS_NAME)["last_error"] is None
    st = _install(tmp_path, Fake())
    assert st["installed_commit"] == TIP and st["last_error"] is None
    (tmp_path / u.STATUS_NAME).write_text("[1, 2]")
    assert u.read_json(tmp_path / u.STATUS_NAME) == {}
    assert u.read_marker(tmp_path / "missing") is None


def test_marker_without_python_counts_as_not_installed(tmp_path):
    venv, _ = _paths(tmp_path)
    venv.mkdir()
    (venv / u.MARKER_NAME).write_text(TIP)
    f = Fake()
    st = _install(tmp_path, f)
    assert st["installed_commit"] == TIP and len(f.calls) > 1  # reinstalled despite same marker


def test_update_never_raises_on_unexpected_runner_error(tmp_path):
    def bad(cmd, env, cwd, timeout):
        raise RuntimeError("weird")

    venv, vendor = _paths(tmp_path)
    st = u.update(venv, vendor, runner=bad, use_git=True, log=lambda *_: None)
    assert "RuntimeError" in st["last_error"]


def test_write_status_failure_is_silent(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    u.write_status(blocker / "sub" / "s.json", {"a": 1})  # parent is a file: OSError swallowed


def test_on_tracked_line():
    assert u.on_tracked_line("0.7.1", "0.7.1") and u.on_tracked_line("0.7.9", "0.7.1")
    assert not u.on_tracked_line("1.0.2", "0.7.1") and not u.on_tracked_line("0.8.0", "0.7.1")
    assert not u.on_tracked_line("garbage", "0.7.1") and not u.on_tracked_line("v1", "0.7.1")


def test_default_runner_runs_a_real_process():
    code, out = u._default_runner([sys.executable, "-c", "print('hi')"], u.scrubbed_env(), None, 30)
    assert code == 0 and "hi" in out


def test_read_track_config_from_a_plan_yaml(tmp_path):
    y = tmp_path / "r.yaml"
    y.write_text(
        'x:\n  pinned_version: "9.9"\nbias:\n  provider: tradingagents\n  pinned_version: "0.7.1"  # c\n'
        '  track_branch: "0.7.x"  # d\n\nsmt: {}\n'
    )
    assert u.read_track_config(y) == ("0.7.x", "0.7.1")
    y.write_text("bias:\n  pinned_version: 0.7.1\n")
    assert u.read_track_config(y) == (u.DEFAULT_BRANCH, "0.7.1")
    assert u.read_track_config(tmp_path / "none.yaml") == (u.DEFAULT_BRANCH, None)
    real = Path(__file__).resolve().parents[3] / "config" / "rules" / "lucid_flex_25k.yaml"
    assert u.read_track_config(real) == ("0.7.x", "0.7.1")


def _zip(commit, top=None):
    import io
    import zipfile

    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr(f"{top or 'TradingAgents-' + commit}/pyproject.toml", "x")
    return b.getvalue()


def _http(commit=TIP, zip_top=None, fail=False):
    seen = []

    def get(url, timeout, headers):
        seen.append(url)
        if fail:
            raise OSError("offline")
        if "/commits/" in url:
            assert headers["Accept"] == "application/vnd.github.sha"
            return (commit + "\n").encode()
        return _zip(TIP, zip_top)

    get.seen = seen
    return get


def test_no_git_uses_github_api_and_zip(tmp_path):
    f, h = Fake(), _http()
    venv, vendor = _paths(tmp_path)
    st = u.update(venv, vendor, runner=f, win=False, use_git=False, http_get=h, log=lambda *_: None)
    assert st["last_error"] is None and u.read_marker(venv) == TIP
    assert h.seen[0].endswith("/TauricResearch/TradingAgents/commits/0.7.x")
    assert h.seen[1].endswith(f"/TradingAgents/archive/{TIP}.zip")
    assert (vendor / "pyproject.toml").exists() and not any(c[0][0] == "git" for c, _ in f.calls)


def test_no_git_failures_are_reported(tmp_path):
    venv, vendor = _paths(tmp_path)
    st = u.update(venv, vendor, runner=Fake(), win=False, use_git=False, http_get=_http(fail=True), log=print)
    assert "cannot reach GitHub" in st["last_error"]
    st = u.update(venv, vendor, runner=Fake(), win=False, use_git=False, http_get=_http(commit="nope"), log=print)
    assert "not found" in st["last_error"]
    st = u.update(venv, vendor, runner=Fake(), win=False, use_git=False, http_get=_http(zip_top="Other-abc"), log=print)
    assert "not the expected commit" in st["last_error"]
    bad = lambda url, t, h: b"x" * 40 if "/commits/" in url else b"not a zip"  # noqa: E731
    st = u.update(venv, vendor, runner=Fake(), win=False, use_git=False, http_get=bad, log=print)
    assert "not found" in st["last_error"]  # 'xxxx' is not a sha


def test_no_git_bad_zip_is_reported(tmp_path):
    venv, vendor = _paths(tmp_path)
    ok = lambda url, t, h: TIP.encode() if "/commits/" in url else b"not a zip"  # noqa: E731
    st = u.update(venv, vendor, runner=Fake(), win=False, use_git=False, http_get=ok, log=print)
    assert "source download failed" in st["last_error"]


def test_git_autodetect(tmp_path, monkeypatch):
    monkeypatch.setattr(u.shutil, "which", lambda _n: None)
    venv, vendor = _paths(tmp_path)
    st = u.update(venv, vendor, runner=Fake(), win=False, http_get=_http(), log=lambda *_: None)
    assert st["last_error"] is None  # went through the API + zip path


# ---- audit fixes (edge-case audit of D234) ----
def test_force_rmtree_removes_read_only_files(tmp_path):
    """Windows git writes .git objects read-only: the vendor dir must still be removable and re-creatable."""
    import os
    import stat

    from app.bias.ta_updater import _force_rmtree

    d = tmp_path / "vendor" / ".git" / "objects"
    d.mkdir(parents=True)
    f = d / "pack"
    f.write_text("x")
    os.chmod(f, stat.S_IREAD)
    _force_rmtree(tmp_path / "vendor")
    assert not (tmp_path / "vendor").exists()
    _force_rmtree(tmp_path / "missing")  # a missing path is not an error


def _venv(root, name, win=False):
    py = root / name / ("Scripts/python.exe" if win else "bin/python")
    py.parent.mkdir(parents=True)
    py.write_text("py")
    return root / name


def test_swap_never_promotes_a_stuck_old_over_the_live_venv(tmp_path, monkeypatch):
    import pytest

    from app import bias
    from app.bias import ta_updater as u

    live = _venv(tmp_path, ".venv-ta")
    staging = _venv(tmp_path, ".venv-ta.staging")
    old = _venv(tmp_path, ".venv-ta.old")
    monkeypatch.setattr(u, "_force_rmtree", lambda p: None)  # the leftover .old cannot be removed (locked file)
    with pytest.raises(u.UpdateError):
        u._swap(staging, live)
    assert (live / "bin/python").exists() and (old / "bin/python").exists() and staging.exists()
    assert bias  # module imported


def test_recover_old_puts_a_working_old_venv_back(tmp_path):
    from app.bias.ta_updater import recover_old

    old = _venv(tmp_path, ".venv-ta.old")
    recover_old(tmp_path / ".venv-ta")
    assert (tmp_path / ".venv-ta" / "bin/python").exists() and not old.exists()
    live = _venv(tmp_path, "live")
    _venv(tmp_path, "live.old")
    recover_old(live)  # a live venv is never replaced
    assert (tmp_path / "live.old").exists()


def test_scrubbed_env_never_prompts_for_git_credentials():
    from app.bias.ta_updater import scrubbed_env

    e = scrubbed_env({"PATH": "/bin", "PAYTIENCE_MASTER_KEY": "x"})
    assert e["GIT_TERMINAL_PROMPT"] == "0" and "PAYTIENCE_MASTER_KEY" not in e
