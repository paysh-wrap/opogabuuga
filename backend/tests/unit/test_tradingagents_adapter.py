import pytest

from app.bias.tradingagents_adapter import TradingAgentsAdapter, map_rating

RMAP = {
    "BUY": "LONG_ONLY",
    "OVERWEIGHT": "LONG_ONLY",
    "HOLD": "NEUTRAL",
    "UNDERWEIGHT": "SHORT_ONLY",
    "SELL": "SHORT_ONLY",
}


@pytest.mark.parametrize(
    "raw,mapped,alert",
    [
        ("Buy", "LONG_ONLY", False),
        ("Overweight", "LONG_ONLY", False),
        ("OVERWEIGHT", "LONG_ONLY", False),
        ("Hold", "NEUTRAL", False),
        ("Underweight", "SHORT_ONLY", False),
        ("Sell", "SHORT_ONLY", False),
        ("REVIEW", "NO_TRADE", True),
        ("strong buy!!", "NO_TRADE", True),
        ("", "NO_TRADE", True),
        (None, "NO_TRADE", True),
    ],
)
def test_five_tier_map(raw, mapped, alert):
    assert map_rating(raw, RMAP) == (mapped, alert)


def test_env_uses_best_models_then_catalog_defaults():
    cat = {
        "anthropic": {"quick": ["claude-sonnet-5"], "deep": ["claude-opus-x"]},
        "google": {"quick": ["g1"], "deep": ["g2"]},
    }
    env = TradingAgentsAdapter.env_for({"llm_provider": "anthropic", "api_key": "k"}, cat)
    assert env == {
        "ANTHROPIC_API_KEY": "k",
        "TRADINGAGENTS_LLM_PROVIDER": "anthropic",
        "TRADINGAGENTS_QUICK_THINK_LLM": "claude-sonnet-5",
        "TRADINGAGENTS_DEEP_THINK_LLM": "claude-opus-5-5",
    }
    k = TradingAgentsAdapter.env_for({"llm_provider": "kimi", "api_key": "k"}, None)
    assert k["MOONSHOT_API_KEY"] == "k" and k["TRADINGAGENTS_DEEP_THINK_LLM"] == "kimi-k3"
    q = TradingAgentsAdapter.env_for({"llm_provider": "qwen", "api_key": "k"}, None)
    assert q["DASHSCOPE_API_KEY"] == "k" and q["TRADINGAGENTS_QUICK_THINK_LLM"] == "qwen3.8-flash"
    g = TradingAgentsAdapter.env_for({"llm_provider": "google", "api_key": "k"}, cat)
    assert g["TRADINGAGENTS_DEEP_THINK_LLM"] == "g2"  # no best-model entry → catalog default
    env = TradingAgentsAdapter.env_for({"llm_provider": "openai", "api_key": "k", "quick_think_llm": "m1"}, cat)
    assert env["TRADINGAGENTS_QUICK_THINK_LLM"] == "m1" and "TRADINGAGENTS_DEEP_THINK_LLM" not in env


async def test_timeout_and_missing_install(tmp_path):
    a = TradingAgentsAdapter(str(tmp_path / "nope"), "0.7.1", timeout_s=1)
    assert not (await a.version()).ok
    hang = tmp_path / "hang"
    hang.write_text("#!/bin/sh\nsleep 30\n")
    hang.chmod(0o755)
    a = TradingAgentsAdapter(str(hang), "0.7.1", timeout_s=0.5)
    r = await a._call({"cmd": "run"}, timeout_s=0.5)
    assert not r.ok and r.data["error"].startswith("timeout")


async def test_parent_api_keys_not_leaked_to_runner(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "parent-secret")
    dump = tmp_path / "envdump"
    dump.write_text('#!/bin/sh\ncat >/dev/null\nprintf \'{"ok": true, "k": "%s"}\' "$OPENAI_API_KEY"\n')
    dump.chmod(0o755)
    r = await TradingAgentsAdapter(str(dump), "0.7.1", 5)._call({"cmd": "version"})
    assert r.data["k"] == ""


def test_qwen_shared_models_url_and_denied_error(monkeypatch):
    """D116: TradingAgents + Vibe-Trading resolve the SAME Qwen model ids and base URL; a 403 names the model."""
    from app.bias import vibe_trading as vt
    from app.bias.tradingagents_adapter import llm_error, used_models
    from app.connections.registry import QWEN_DEFAULT_BASE_URL, explain_llm_error, qwen_base_url, qwen_model

    monkeypatch.delenv("PAYTIENCE_QWEN_BASE_URL", raising=False)
    monkeypatch.delenv("PAYTIENCE_QWEN_QUICK_MODEL", raising=False)
    assert qwen_base_url() == QWEN_DEFAULT_BASE_URL
    ta = TradingAgentsAdapter.env_for({"llm_provider": "qwen", "api_key": "sk-ws-1"}, None)
    v = vt.env_for({"llm_provider": "qwen", "api_key": "sk-ws-1"})
    assert v["LANGCHAIN_MODEL_NAME"] == ta["TRADINGAGENTS_QUICK_THINK_LLM"] == qwen_model("quick")
    assert v["DASHSCOPE_BASE_URL"] == ta["DASHSCOPE_BASE_URL"] == QWEN_DEFAULT_BASE_URL
    monkeypatch.setenv("PAYTIENCE_QWEN_BASE_URL", "https://ws.example/compatible-mode/v1/")
    monkeypatch.setenv("PAYTIENCE_QWEN_QUICK_MODEL", "qwen-plus")
    ta = TradingAgentsAdapter.env_for({"llm_provider": "qwen", "api_key": "k"}, None)
    v = vt.env_for({"llm_provider": "qwen", "api_key": "k"})
    assert ta["DASHSCOPE_BASE_URL"] == v["DASHSCOPE_BASE_URL"] == "https://ws.example/compatible-mode/v1"
    assert ta["TRADINGAGENTS_QUICK_THINK_LLM"] == v["LANGCHAIN_MODEL_NAME"] == "qwen-plus"
    msg = llm_error("Error code: 403 - Access to model denied", "qwen", ta, v)
    assert "qwen-plus" in msg and "qwen3.8-max" in msg and "denied" in msg
    assert used_models(None) == []
    assert explain_llm_error("timeout", "qwen", ["m"]) == "timeout"
    assert "unknown" in explain_llm_error("403", "qwen", [])


def test_qwen_workspace_base_url_field_is_used_and_limited(monkeypatch):
    """D233: the Connections 'Qwen base URL' field (workspace keys sk-ws-…) reaches TradingAgents + Vibe-Trading; only
    https aliyuncs.com / alibabacloud.com addresses are accepted so the key cannot be sent elsewhere."""
    import pytest

    from app.bias import vibe_trading as vt
    from app.connections.registry import qwen_base_url

    monkeypatch.delenv("PAYTIENCE_QWEN_BASE_URL", raising=False)
    ws = "https://ws-abc.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1/"
    creds = {"llm_provider": "qwen", "api_key": "sk-ws-1", "qwen_base_url": ws}
    assert TradingAgentsAdapter.env_for(creds, None)["DASHSCOPE_BASE_URL"] == ws.rstrip("/")
    assert vt.env_for(creds)["DASHSCOPE_BASE_URL"] == ws.rstrip("/")
    for bad in (
        "http://dashscope-intl.aliyuncs.com/x",
        "https://evil.example/v1",
        "https://u:p@x.aliyuncs.com/v1",
        "https://aliyuncs.com.evil.example/v1",
    ):
        with pytest.raises(ValueError):
            qwen_base_url(bad)


async def test_qwen_save_test_calls_the_chosen_model():
    """D233: Save & Test no longer says 'accepted' for a key whose model is denied (HTTP 403 on the chat call)."""
    import httpx

    from app.connections.testers import test_llm_key

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": []})
        return httpx.Response(403, json={"error": "Access to model denied"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        bad = await test_llm_key("qwen", "sk-ws-1", http, "", ("qwen3.8-flash",))
    assert not bad.ok and "qwen3.8-flash" in bad.detail and "403" in bad.detail

    def ok_handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [], "choices": []})

    async with httpx.AsyncClient(transport=httpx.MockTransport(ok_handler)) as http:
        good = await test_llm_key("qwen", "sk-ws-1", http, "", ("qwen3.8-flash",))
    assert good.ok and "qwen3.8-flash" in good.detail


def test_usable_trade_date_never_in_the_future(monkeypatch):
    """After the close the session date is tomorrow: TradingAgents refuses a future trade_date."""
    from datetime import date, timedelta

    from app.bias.tradingagents_adapter import usable_trade_date

    today = date.today()
    assert usable_trade_date(today + timedelta(days=1)) <= today
    assert usable_trade_date(date(2026, 1, 5)) == date(2026, 1, 5)  # backfill dates unchanged


async def test_child_env_is_an_allowlist_not_a_denylist(tmp_path, monkeypatch):
    """D234 regression: PAYTIENCE_* secrets in the parent env never reach the TradingAgents process."""
    import json
    import sys

    monkeypatch.setenv("PAYTIENCE_MASTER_KEY", "master-secret")
    monkeypatch.setenv("PAYTIENCE_WEBHOOK_SECRET", "hook-secret")
    monkeypatch.setenv("PAYTIENCE_DATABASE_URL", "sqlite:///x")
    monkeypatch.setenv("OPENAI_API_KEY", "parent-openai")
    monkeypatch.setenv("SOME_TOKEN_THING", "x")
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    monkeypatch.setenv("TRADINGAGENTS_RESULTS_DIR", "/r")
    runner = tmp_path / "ta_runner.py"
    runner.write_text(
        "import json, os, sys\nsys.stdin.read()\nprint(json.dumps({'ok': True, 'env': dict(os.environ)}))\n"
    )
    monkeypatch.setattr("app.bias.tradingagents_adapter.RUNNER", runner)
    a = TradingAgentsAdapter(sys.executable, "0.7.1", 30)
    env = a.env_for({"llm_provider": "qwen", "api_key": "run-key"}, None)
    res = await a._call({"cmd": "version"}, env)
    child = res.data["env"]
    assert res.ok
    assert not any(k.startswith("PAYTIENCE_") for k in child)
    assert "OPENAI_API_KEY" not in child and "SOME_TOKEN_THING" not in child
    assert child["DASHSCOPE_API_KEY"] == "run-key" and child["TRADINGAGENTS_LLM_PROVIDER"] == "qwen"
    assert child["TRADINGAGENTS_RESULTS_DIR"] == "/r" and child["PATH"] == "/usr/bin:/bin"
    assert json.dumps(child).count("master-secret") == 0


async def test_vibe_trading_child_env_is_scrubbed(tmp_path, monkeypatch):
    import stat

    from app.bias import vibe_trading as vt

    monkeypatch.setenv("PAYTIENCE_MASTER_KEY", "master-secret")
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    out = tmp_path / "env.txt"
    exe = tmp_path / "vibe-trading"
    exe.write_text(f"#!/bin/sh\nenv > {out}\n")
    exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
    await vt.run(exe, {"ANTHROPIC_API_KEY": "run-key"}, "hi", tmp_path / "home", timeout_s=20)
    text = out.read_text()
    assert "PAYTIENCE_MASTER_KEY" not in text and "master-secret" not in text
    assert "ANTHROPIC_API_KEY=run-key" in text and "PATH=/usr/bin:/bin" in text


def test_qwen_base_url_reaches_tradingagents_through_its_own_setting():
    """TradingAgents ignores DASHSCOPE_BASE_URL for qwen; only TRADINGAGENTS_LLM_BACKEND_URL moves the endpoint."""
    ws = "https://token-plan.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1"
    env = TradingAgentsAdapter.env_for({"llm_provider": "qwen", "api_key": "sk-sp-1", "qwen_base_url": ws}, None)
    assert env["TRADINGAGENTS_LLM_BACKEND_URL"] == ws and env["DASHSCOPE_BASE_URL"] == ws
    env2 = TradingAgentsAdapter.env_for({"llm_provider": "qwen", "api_key": "k"}, None)
    assert env2["TRADINGAGENTS_LLM_BACKEND_URL"].startswith("https://dashscope-intl.aliyuncs.com")


async def test_timeout_is_a_clear_result_not_an_internal_error(tmp_path, monkeypatch):
    """A timed-out run used to call os.killpg / signal.SIGKILL, which do not exist on Windows (AttributeError ->
    HTTP 500 'internal error'). It must come back as a normal failed result that names the limit."""
    import sys

    from app.bias import tradingagents_adapter as m

    runner = tmp_path / "slow_runner.py"
    runner.write_text("import time\ntime.sleep(60)\n")
    monkeypatch.setattr(m, "RUNNER", runner)
    ta = m.TradingAgentsAdapter(sys.executable, "0.7.1", timeout_s=1)
    res = await ta._call({"cmd": "run"}, None, 1)
    assert not res.ok and "timeout" in res.data["error"] and "min" in res.data["error"]


def test_kill_tree_is_safe_for_a_missing_process():
    import os

    from app.bias.ta_updater import kill_tree

    kill_tree(2**22 + os.getpid())  # no such process: must not raise


async def test_run_bias_holds_no_write_lock_during_a_run(tmp_path):
    """A pending write before run_bias (the retry job's setting) must be committed first, so other writers (login,
    trading) are never locked out for the length of a TradingAgents run."""
    import contextlib

    from sqlalchemy import text

    from app.bias.service import run_bias
    from app.db import make_engine, make_sessionmaker

    eng = make_engine(f"sqlite:///{tmp_path / 'b.db'}")
    with eng.begin() as c:
        c.execute(text("create table t (x int)"))
    s = make_sessionmaker(eng)()
    s.execute(text("insert into t values (1)"))  # pending write, like set_setting before the call
    with contextlib.suppress(Exception):  # no app tables here: only the lock matters
        await run_bias(s, None, None, None, None, None, lambda *a: None, only=[])
    other = make_sessionmaker(eng)()
    other.execute(text("insert into t values (2)"))
    other.commit()  # raised 'database is locked' before the fix
