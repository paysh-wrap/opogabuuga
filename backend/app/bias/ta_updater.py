"""D234: install the NEWEST TradingAgents of the Python release line at every app launch.

Stdlib only (start.py and the desktop launcher import this file; the app imports it for the status + env allowlist).
Upstream v1.x is a TypeScript rewrite without a Python package, so we never follow tags: we follow the tip of the
branch `0.7.x` (bias.track_branch). TradingAgents stays advice only (D176); nothing here touches trading code.

Flow (`update`): resolve the branch tip (git ls-remote) -> same as the marker -> done; else fetch that exact commit,
build a STAGING venv, pip install with a scrubbed environment, keyless smoke check, swap into the live venv, write the
marker. Any failure keeps what is installed, records the error in a small JSON status file and returns - it never
raises, so a launcher can never be blocked or aborted by it (non-negotiable 8: the app shows the error)."""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO_URL = "https://github.com/TauricResearch/TradingAgents.git"
DEFAULT_BRANCH = "0.7.x"
MARKER_NAME = ".paytience_ta_commit"  # inside the venv dir: the commit that venv was built from
STATUS_NAME = ".paytience_ta_status.json"  # next to the venv dir: what the app shows on Connections
LS_REMOTE_TIMEOUT_S = 30.0
GIT_TIMEOUT_S = 300.0
PIP_TIMEOUT_S = 600.0
SMOKE_TIMEOUT_S = 120.0

# What a child process (git, pip, TradingAgents) may inherit. Nothing else: no PAYTIENCE_* (master key, webhook
# secret), no *_API_KEY. Names compare upper-case (Windows env names are case-insensitive).
_ALLOW_EXACT = frozenset(
    {
        "PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "OS", "NUMBER_OF_PROCESSORS",
        "PROCESSOR_ARCHITECTURE", "TEMP", "TMP", "TMPDIR", "HOME", "HOMEDRIVE", "HOMEPATH", "USER", "USERNAME",
        "LOGNAME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)",
        "PROGRAMW6432", "COMMONPROGRAMFILES", "COMPUTERNAME", "LANG", "LANGUAGE", "TZ", "PYTHONUTF8",
        "PYTHONIOENCODING", "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE",
        "GIT_SSL_CAINFO", "PIP_CERT", "PIP_INDEX_URL", "PIP_EXTRA_INDEX_URL", "HTTP_PROXY", "HTTPS_PROXY",
        "NO_PROXY", "ALL_PROXY", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME",
    }
)  # fmt: skip
_ALLOW_PREFIX = ("LC_",)
_DENY_PREFIX = ("PAYTIENCE_",)
_DENY_SUFFIX = ("_API_KEY",)

Runner = Callable[[list[str], dict[str, str], "Path | None", float], tuple[int, str]]
CmdBuilder = Callable[[Path], list[str]]
HttpGet = Callable[[str, float, dict[str, str]], bytes]  # (url, timeout, headers) -> body
HTTP_TIMEOUT_S = 120.0


def scrubbed_env(
    source: Mapping[str, str] | None = None,
    extra: Mapping[str, str] | None = None,
    allow_prefix: tuple[str, ...] = (),
) -> dict[str, str]:
    """Allowlisted copy of the environment (+ `extra`, which is added unfiltered: the caller's explicit run env)."""
    src = os.environ if source is None else source
    out: dict[str, str] = {}
    for k, v in src.items():
        u = k.upper()
        if u.startswith(_DENY_PREFIX) or u.endswith(_DENY_SUFFIX):
            continue
        if u in _ALLOW_EXACT or u.startswith(_ALLOW_PREFIX + allow_prefix):
            out[k] = v
    out.update(extra or {})
    out.setdefault("GIT_TERMINAL_PROMPT", "0")  # never wait for a credential prompt
    out.setdefault("GCM_INTERACTIVE", "never")
    return out


def kill_tree(pid: int) -> None:
    """Stop a subprocess AND its children on any OS. POSIX: the process group (the child was started in its own
    session). Windows has no killpg / SIGKILL (calling them raised AttributeError, so a timed-out TradingAgents run
    ended as an 'internal error'): taskkill /T takes the whole tree."""
    import signal

    if os.name == "nt":
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            subprocess.run(  # noqa: S603
                ["taskkill", "/F", "/T", "/PID", str(pid)],  # noqa: S607
                capture_output=True,
                timeout=20,
                check=False,
                stdin=subprocess.DEVNULL,
            )
        return
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(pid, signal.SIGKILL)


def venv_python(venv_dir: Path, win: bool | None = None) -> Path:
    win = os.name == "nt" if win is None else win
    return venv_dir / ("Scripts/python.exe" if win else "bin/python")


def status_path_for(python_bin: str | Path) -> Path:
    """<root>/.venv-ta/(bin|Scripts)/python -> <root>/.paytience_ta_status.json"""
    return Path(python_bin).parent.parent.parent / STATUS_NAME


def _force_rmtree(path: Path) -> None:
    """rmtree that also removes read-only files (git writes .git objects read-only on Windows). Best effort: whatever
    still cannot be removed stays and the callers check for it."""

    def _onerr(func: Callable[..., Any], p: str, _exc: object) -> None:
        with contextlib.suppress(OSError):
            os.chmod(p, 0o700)
            func(p)

    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=_onerr)  # type: ignore[call-arg]
    else:
        shutil.rmtree(path, onerror=_onerr)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _default_runner(cmd: list[str], env: dict[str, str], cwd: Path | None, timeout: float) -> tuple[int, str]:
    r = subprocess.run(  # noqa: S603 - argv list built by this module, no shell
        cmd, env=env, cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False, stdin=subprocess.DEVNULL
    )
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def _default_http_get(url: str, timeout: float, headers: dict[str, str]) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "paytience-ta-updater", **headers})  # noqa: S310 - https only
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310
        return bytes(r.read())


def _owner_repo(repo_url: str) -> str:
    return repo_url.removesuffix("/").removesuffix(".git").split("github.com/", 1)[-1]


# ---------- status + marker files (corrupt or missing = "not installed", never an exception) ----------
def read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def read_status(path: Path) -> dict[str, Any]:
    d = read_json(path)
    return {
        k: (d.get(k) if isinstance(d.get(k), str) else None)
        for k in (
            "branch", "installed_commit", "installed_version", "latest_commit", "last_attempt", "last_success",
            "last_error",
        )
    }  # fmt: skip


def write_status(path: Path, status: dict[str, Any]) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(status, indent=2), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass  # the launcher prints the same text; a read-only disk must not stop the app


def read_marker(venv_dir: Path) -> str | None:
    try:
        v = (venv_dir / MARKER_NAME).read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return v if len(v) == 40 and all(c in "0123456789abcdef" for c in v) else None


def app_status(python_bin: str | Path) -> dict[str, Any]:
    """What the app shows: the status file, with the installed commit read from the venv's own marker."""
    st = read_status(status_path_for(python_bin))
    st["installed_commit"] = installed_commit(python_bin)
    return st


def installed_commit(python_bin: str | Path) -> str | None:
    return read_marker(Path(python_bin).parent.parent)


# ---------- version line ----------
def _line(v: str) -> tuple[str, str] | None:
    parts = v.strip().lstrip("v").split(".")
    if len(parts) < 2 or not parts[0].isdigit() or not parts[1].isdigit():
        return None
    return parts[0], parts[1]


def on_tracked_line(installed: str, reference: str) -> bool:
    """Same major.minor as `bias.pinned_version` (0.7.x): a 1.x or 0.8 build is a different product / line."""
    a, b = _line(installed), _line(reference)
    return a is not None and a == b


def read_track_config(rules_yaml: Path) -> tuple[str, str | None]:
    """(bias.track_branch, bias.pinned_version) from a rules yaml, without a YAML library (the launchers run before
    the app venv exists). Missing file / key -> (DEFAULT_BRANCH, None)."""
    import re

    try:
        text = rules_yaml.read_text(encoding="utf-8")
    except OSError:
        return DEFAULT_BRANCH, None
    block = re.search(r"^bias:\s*\n((?:[ \t]+.*\n|\s*\n)+)", text, flags=re.M)
    body = block.group(1) if block else ""

    def val(key: str) -> str | None:
        m = re.search(rf"^\s+{key}:\s*[\"']?([^\"'\s#]+)", body, flags=re.M)
        return m.group(1) if m else None

    return val("track_branch") or DEFAULT_BRANCH, val("pinned_version")


# ---------- steps ----------
class UpdateError(Exception):
    pass


def resolve_tip(
    branch: str, repo_url: str, runner: Runner, use_git: bool = True, http_get: HttpGet = _default_http_get
) -> str:
    """Commit at the tip of `branch`: `git ls-remote`, or (no git installed: desktop app) the GitHub API."""
    if not use_git:
        try:
            body = http_get(
                f"https://api.github.com/repos/{_owner_repo(repo_url)}/commits/{branch}",
                LS_REMOTE_TIMEOUT_S,
                {"Accept": "application/vnd.github.sha"},
            )
        except (OSError, ValueError) as e:  # URLError / HTTPError / timeout are OSError
            raise UpdateError(f"cannot reach GitHub ({type(e).__name__}); keeping the installed version") from e
        sha = body.decode("ascii", "replace").strip().lower()
        if len(sha) != 40 or any(c not in "0123456789abcdef" for c in sha):
            raise UpdateError(f"branch {branch} not found on {repo_url}")
        return sha
    try:
        code, out = runner(
            ["git", "ls-remote", repo_url, f"refs/heads/{branch}"], scrubbed_env(), None, LS_REMOTE_TIMEOUT_S
        )
    except (OSError, subprocess.SubprocessError) as e:
        raise UpdateError(f"cannot reach GitHub or run git ({type(e).__name__}); keeping the installed version") from e
    if code != 0:
        raise UpdateError(f"git ls-remote failed (exit {code}): {out.strip()[-200:]}")
    for line in out.splitlines():
        sha, _, ref = line.partition("\t")
        if ref.strip() == f"refs/heads/{branch}" and len(sha) == 40:
            return sha.lower()
    raise UpdateError(f"branch {branch} not found on {repo_url}")


def _run_step(runner: Runner, what: str, cmd: list[str], env: dict[str, str], cwd: Path | None, timeout: float) -> str:
    try:
        code, out = runner(cmd, env, cwd, timeout)
    except (OSError, subprocess.SubprocessError) as e:
        raise UpdateError(f"{what} failed ({type(e).__name__})") from e
    if code != 0:
        raise UpdateError(f"{what} failed (exit {code}): {out.strip()[-300:]}")
    return out


def fetch_zip(vendor: Path, commit: str, repo_url: str, http_get: HttpGet) -> None:
    """No git: the GitHub source archive of exactly `commit` (the commit is in the URL)."""
    _force_rmtree(vendor)
    try:
        body = http_get(f"https://github.com/{_owner_repo(repo_url)}/archive/{commit}.zip", HTTP_TIMEOUT_S * 5, {})
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            names = z.namelist()
            top = names[0].split("/", 1)[0] if names else ""
            if not top.endswith(commit):
                raise UpdateError("downloaded archive is not the expected commit")
            vendor.parent.mkdir(parents=True, exist_ok=True)
            tmp = vendor.with_name(vendor.name + ".unzip")
            _force_rmtree(tmp)
            z.extractall(tmp)  # zipfile drops absolute / '..' member paths
    except (OSError, zipfile.BadZipFile) as e:
        raise UpdateError(f"source download failed ({type(e).__name__})") from e
    os.replace(tmp / top, vendor)
    _force_rmtree(tmp)


def fetch_commit(vendor: Path, commit: str, repo_url: str, runner: Runner) -> None:
    """Exactly `commit` (not 'whatever the branch is now') into a fresh vendor dir."""
    _force_rmtree(vendor)
    vendor.mkdir(parents=True, exist_ok=True)
    env = scrubbed_env()
    _run_step(runner, "git init", ["git", "init", "-q", str(vendor)], env, None, GIT_TIMEOUT_S)
    _run_step(
        runner,
        "git fetch",
        ["git", "-C", str(vendor), "fetch", "-q", "--depth", "1", repo_url, commit],
        env,
        None,
        GIT_TIMEOUT_S,
    )
    _run_step(
        runner,
        "git checkout",
        ["git", "-C", str(vendor), "checkout", "-q", "--detach", "FETCH_HEAD"],
        env,
        None,
        GIT_TIMEOUT_S,
    )
    head = _run_step(runner, "git rev-parse", ["git", "-C", str(vendor), "rev-parse", "HEAD"], env, None, GIT_TIMEOUT_S)
    if head.strip().lower() != commit:
        raise UpdateError(f"fetched commit {head.strip()[:12]} is not the expected {commit[:12]}")


_SMOKE = (
    "import json, tradingagents;"
    "from tradingagents.graph.trading_graph import TradingAgentsGraph as G;"
    "p = callable(getattr(G, 'propagate', None));"
    "print(json.dumps({'version': str(tradingagents.__version__), 'propagate': p}))"
)


def smoke(py: Path, runner: Runner) -> str:
    """Keyless check in the given venv: the Python API ta_runner.py needs exists. Returns the version string."""
    out = _run_step(runner, "smoke check", [str(py), "-I", "-c", _SMOKE], scrubbed_env(), None, SMOKE_TIMEOUT_S)
    try:
        data = json.loads(out.strip().splitlines()[-1])
        version, has_propagate = str(data["version"]), bool(data["propagate"])
    except (IndexError, ValueError, KeyError, TypeError) as e:
        raise UpdateError("smoke check gave no readable result (no TradingAgentsGraph / version)") from e
    if not has_propagate or not version.strip():
        raise UpdateError("smoke check: TradingAgentsGraph.propagate missing (not the Python TradingAgents)")
    return version.strip()


def _std_venv(path: Path) -> list[str]:
    return [sys.executable, "-m", "venv", str(path)]


def _std_pip(vpy: Path, src: Path) -> list[str]:
    return [str(vpy), "-m", "pip", "install", "-q", str(src)]


def update(
    venv_dir: Path,
    vendor_dir: Path,
    *,
    branch: str = DEFAULT_BRANCH,
    reference_version: str | None = None,
    repo_url: str = REPO_URL,
    status_file: Path | None = None,
    runner: Runner | None = None,
    venv_cmd: CmdBuilder | None = None,
    pip_cmd: Callable[[Path, Path], list[str]] | None = None,
    win: bool | None = None,
    use_git: bool | None = None,
    http_get: HttpGet = _default_http_get,
    log: Callable[[str], None] = print,
) -> dict[str, Any]:
    """Install the tip of `branch` if it differs from what is installed. Never raises; returns the status dict."""
    run = runner or _default_runner
    sfile = status_file or venv_dir.parent / STATUS_NAME
    status = read_status(sfile)
    status.update(branch=branch, last_attempt=_now(), last_error=None)
    recover_old(venv_dir, win)
    have = read_marker(venv_dir)
    if have is None or not venv_python(venv_dir, win).exists():
        have = None
        status["installed_commit"] = None
    else:
        status["installed_commit"] = have
    try:
        git = shutil.which("git") is not None if use_git is None else use_git
        src = (branch, reference_version, repo_url)
        _update(status, have, venv_dir, vendor_dir, src, (run, git, http_get), (venv_cmd, pip_cmd, win), log)
    except UpdateError as e:
        status["last_error"] = str(e)
        log(f"  ! TradingAgents auto-update: {e}")
    except Exception as e:  # a launcher must never die on this
        status["last_error"] = f"unexpected {type(e).__name__}: {str(e)[:200]}"
        log(f"  ! TradingAgents auto-update: {status['last_error']}")
    finally:
        _force_rmtree(venv_dir.with_name(venv_dir.name + ".staging"))
    write_status(sfile, status)
    return status


def _update(
    status: dict[str, Any],
    have: str | None,
    venv_dir: Path,
    vendor_dir: Path,
    src: tuple[str, str | None, str],
    net: tuple[Runner, bool, HttpGet],
    build: tuple[CmdBuilder | None, Callable[[Path, Path], list[str]] | None, bool | None],
    log: Callable[[str], None],
) -> None:
    branch, reference_version, repo_url = src
    run, git, http_get = net
    venv_cmd, pip_cmd, win = build
    tip = resolve_tip(branch, repo_url, run, git, http_get)
    status["latest_commit"] = tip
    if have == tip:
        log(f"  TradingAgents is current ({tip[:10]}, branch {branch}).")
        return
    log(f"  Installing TradingAgents {tip[:10]} (tip of branch {branch}) - a few minutes...")
    if git:
        fetch_commit(vendor_dir, tip, repo_url, run)
    else:
        fetch_zip(vendor_dir, tip, repo_url, http_get)
    staging = venv_dir.with_name(venv_dir.name + ".staging")
    _force_rmtree(staging)
    env = scrubbed_env()  # no PAYTIENCE_*, no *_API_KEY reaches pip or the package's build/install code
    _run_step(run, "venv create", (venv_cmd or _std_venv)(staging), env, None, PIP_TIMEOUT_S)
    spy = venv_python(staging, win)
    _run_step(run, "pip install", (pip_cmd or _std_pip)(spy, vendor_dir), env, None, PIP_TIMEOUT_S)
    version = smoke(spy, run)
    if reference_version and not on_tracked_line(version, reference_version):
        raise UpdateError(f"built version {version} is not on the {reference_version} line; not installed")
    (staging / MARKER_NAME).write_text(tip, encoding="utf-8")  # travels with the venv: no window without a marker
    (staging / ".paytience-ok").write_text("ok", encoding="utf-8")  # the desktop launcher's own readiness marker
    moved = _swap(staging, venv_dir)
    try:
        smoke(venv_python(venv_dir, win), run)  # venvs are not guaranteed relocatable: prove it works where it lives
    except UpdateError:
        if moved:  # only a venv THIS call moved aside may be put back
            _restore(venv_dir)
        else:  # first install and it does not run where it lives: leave nothing that looks installed
            _force_rmtree(venv_dir)
        raise
    _force_rmtree(venv_dir.with_name(venv_dir.name + ".old"))
    status.update(installed_commit=tip, installed_version=version, last_success=_now())
    log(f"  TradingAgents {version} ({tip[:10]}) installed.")


def _swap(staging: Path, venv_dir: Path) -> bool:
    """Put `staging` in place of `venv_dir`. Returns True when the previous venv was moved aside to `.old`. A leftover
    `.old` that cannot be cleared stops the swap BEFORE the live venv is touched (it used to be promoted over it)."""
    old = venv_dir.with_name(venv_dir.name + ".old")
    _force_rmtree(old)
    if old.exists():
        raise UpdateError("an old environment folder is stuck (locked file?); not swapping, keeping the installed one")
    moved = False
    try:
        if venv_dir.exists():
            os.replace(venv_dir, old)
            moved = True
        os.replace(staging, venv_dir)
    except OSError as e:
        if moved:
            _restore(venv_dir)
        raise UpdateError(f"could not swap the new environment in ({type(e).__name__}: {e})") from e
    return moved


def _restore(venv_dir: Path) -> None:
    old = venv_dir.with_name(venv_dir.name + ".old")
    if old.exists():
        _force_rmtree(venv_dir)
        if venv_dir.exists():  # the broken one could not be removed: do not pile the old one on top of it
            return
        with contextlib.suppress(OSError):
            os.replace(old, venv_dir)


def recover_old(venv_dir: Path, win: bool | None = None) -> None:
    """A launcher killed between the two renames leaves no live venv but a working `.old`: put it back."""
    old = venv_dir.with_name(venv_dir.name + ".old")
    if not venv_python(venv_dir, win).exists() and venv_python(old, win).exists():
        _force_rmtree(venv_dir)
        with contextlib.suppress(OSError):
            os.replace(old, venv_dir)
