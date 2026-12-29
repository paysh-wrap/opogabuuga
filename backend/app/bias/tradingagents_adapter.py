"""Adapter for TauricResearch/TradingAgents (pinned, never modified) — §15.

The package lives in its own virtualenv (PAYTIENCE_TA_PYTHON). We talk to it through
`ta_runner.py` over stdin/stdout JSON, so its dependencies can never affect trading and a
hang is bounded by a hard timeout.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import tempfile
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo

from app.bias.ta_updater import kill_tree, scrubbed_env
from app.connections.registry import BEST_MODELS, LLM_PROVIDERS, explain_llm_error, qwen_base_url, qwen_model

Mapped = Literal["LONG_ONLY", "SHORT_ONLY", "NEUTRAL", "NO_TRADE"]
RUNNER = Path(__file__).with_name("ta_runner.py")


def map_rating(raw: str | None, rating_map: dict[str, str]) -> tuple[Mapped, bool]:
    """Five-tier map (§15). Returns (mapped, alert). Unknown text, REVIEW or failure → NO_TRADE + alert."""
    key = (raw or "").strip().upper()
    mapped = rating_map.get(key)
    if mapped in ("LONG_ONLY", "SHORT_ONLY", "NEUTRAL"):
        return mapped, False  # type: ignore[return-value]
    return "NO_TRADE", True


@dataclass(frozen=True)
class RunnerResult:
    ok: bool
    data: dict[str, Any]


def usable_trade_date(d: date) -> date:
    """TradingAgents refuses a future trade date ("trade_date cannot be in the future"). After the close the app's
    session date is already the NEXT trading day (Run now at 19:30 ET asked for tomorrow), so clamp to today's calendar
    date, by the New York clock and by this machine's clock (what TradingAgents compares against). Past dates (backfill)
    and the 05:30 / 08:30 / 09:00 ET pre-open runs (session date = today) are unchanged."""
    return min(d, datetime.now(ZoneInfo("America/New_York")).date(), date.today())


class TradingAgentsAdapter:
    def __init__(self, python_bin: str, pinned_version: str, timeout_s: float) -> None:
        self.python_bin = python_bin
        self.pinned_version = pinned_version
        self.timeout_s = timeout_s

    def installed(self) -> bool:
        return Path(self.python_bin).exists()

    async def _call(
        self, req: dict[str, Any], env_extra: dict[str, str] | None = None, timeout_s: float | None = None
    ) -> RunnerResult:
        if not self.installed():
            return RunnerResult(False, {"error": f"TradingAgents environment not found at {self.python_bin}"})
        # D234: ALLOWLIST, not a denylist - PAYTIENCE_MASTER_KEY, the webhook secret and every other PAYTIENCE_* value
        # (the desktop launcher loads .env into os.environ) must never reach the TradingAgents process. Only the
        # explicit run env (the one LLM key, TRADINGAGENTS_*, DASHSCOPE_*) is added on top.
        env = scrubbed_env(extra=env_extra, allow_prefix=("TRADINGAGENTS_",))
        proc = await asyncio.create_subprocess_exec(
            self.python_bin,
            "-I",
            str(RUNNER),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
            cwd=tempfile.gettempdir(),  # D261: never the app's cwd (inside _internal): it blocks every update
            start_new_session=os.name != "nt",  # POSIX: own process group, so a timeout kills every child it started
        )
        try:
            out, _err = await asyncio.wait_for(
                proc.communicate(json.dumps(req).encode()), timeout=timeout_s or self.timeout_s
            )
        except TimeoutError:
            kill_tree(proc.pid)
            with contextlib.suppress(Exception):
                await asyncio.wait_for(proc.communicate(), timeout=5)  # drain + close the pipes after kill
            return RunnerResult(
                False, {"error": f"timeout: the run took longer than {int((timeout_s or self.timeout_s) / 60)} min"}
            )
        try:
            data = json.loads(out.decode() or "{}")
        except json.JSONDecodeError:
            return RunnerResult(False, {"error": "runner returned invalid JSON"})
        return RunnerResult(bool(data.get("ok")), data)

    async def version(self) -> RunnerResult:
        return await self._call({"cmd": "version"}, timeout_s=60)

    async def catalog(self) -> RunnerResult:
        return await self._call({"cmd": "catalog"}, timeout_s=60)

    @staticmethod
    def env_for(creds: dict[str, str], catalog: dict[str, dict[str, list[str]]] | None) -> dict[str, str]:
        provider = creds["llm_provider"]
        spec = LLM_PROVIDERS[provider]
        quick = creds.get("quick_think_llm") or ""
        deep = creds.get("deep_think_llm") or ""
        opts = (catalog or {}).get(provider, {})
        best = BEST_MODELS.get(provider, {})
        quick = quick or best.get("quick") or (opts.get("quick") or [""])[0]
        deep = deep or best.get("deep") or (opts.get("deep") or [""])[0]
        env = {spec["env"]: creds["api_key"], "TRADINGAGENTS_LLM_PROVIDER": provider}
        if provider == "qwen":  # D116: same base URL + model ids as the connection test
            base = qwen_base_url(creds.get("qwen_base_url") or "")
            env["DASHSCOPE_BASE_URL"] = base
            # TradingAgents' qwen provider ignores DASHSCOPE_BASE_URL (no base_url_env in its provider registry): the
            # endpoint comes ONLY from backend_url / TRADINGAGENTS_LLM_BACKEND_URL, else its fixed international
            # default - where a workspace or Token Plan key gets HTTP 401. (Save & Test used the right address;
            # the real runs did not.)
            env["TRADINGAGENTS_LLM_BACKEND_URL"] = base
            quick = qwen_model("quick", creds.get("quick_think_llm") or "")
            deep = qwen_model("deep", creds.get("deep_think_llm") or "")
        if quick:
            env["TRADINGAGENTS_QUICK_THINK_LLM"] = quick
        if deep:
            env["TRADINGAGENTS_DEEP_THINK_LLM"] = deep
        return env

    async def run(self, ticker: str, today: date, env: dict[str, str]) -> RunnerResult:
        """Daily job: the CURRENT session date. D78 backfill: a past date (TradingAgents takes the trade date; its data
        tools are cut off at that date, news may still leak hindsight → results are flagged BACKFILL)."""
        return await self._call({"cmd": "run", "ticker": ticker, "date": usable_trade_date(today).isoformat()}, env)

    async def research(
        self, ticker: str, today: date, env: dict[str, str], market: str, context: dict[str, Any]
    ) -> RunnerResult:
        """D84: MGC research run (same venv, same key path as `run`): gold-driver analysis → structured setup JSON."""
        req = {
            "cmd": "research",
            "ticker": ticker,
            "date": usable_trade_date(today).isoformat(),
            "market": market,
            "context": context,
        }
        return await self._call(req, env, timeout_s=self.timeout_s * 1.5)


def used_models(*envs: dict[str, str] | None) -> list[str]:
    """D116: the model ids a run was started with (TradingAgents quick/deep) — named in LLM errors."""
    keys = ("TRADINGAGENTS_QUICK_THINK_LLM", "TRADINGAGENTS_DEEP_THINK_LLM")
    return [e[k] for e in envs if e for k in keys if e.get(k)]


def llm_error(err: str, provider: str, *envs: dict[str, str] | None) -> str:
    return explain_llm_error(err, provider, used_models(*envs))
