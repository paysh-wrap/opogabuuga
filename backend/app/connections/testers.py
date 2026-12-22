"""Live credential checks. Read-only calls only — a test must never place an order or send a message."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import httpx

from app.brand import BRAND
from app.connections.registry import LLM_PROVIDERS, qwen_base_url, qwen_model


@dataclass(frozen=True)
class TestResult:
    ok: bool
    detail: str


Tester = Callable[[dict[str, str], httpx.AsyncClient], Awaitable[TestResult]]


def _status_msg(r: httpx.Response, ok_text: str) -> TestResult:
    if r.status_code == 200:
        return TestResult(True, ok_text)
    if r.status_code in (401, 403):
        return TestResult(False, f"Key rejected (HTTP {r.status_code})")
    return TestResult(False, f"Unexpected response HTTP {r.status_code}")


async def test_llm_key(
    provider: str, key: str, http: httpx.AsyncClient, base_url: str = "", models: tuple[str, ...] = ()
) -> TestResult:
    spec = LLM_PROVIDERS.get(provider)
    if spec is None:
        return TestResult(False, f"Unsupported provider {provider!r}")
    headers: dict[str, str]
    if spec["auth"] == "anthropic":
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
    elif spec["auth"] == "google":
        headers = {"x-goog-api-key": key}
    else:
        headers = {"Authorization": f"Bearer {key}"}
    url = spec["models_url"]
    base = ""
    if provider == "qwen":  # D116: the same endpoint TradingAgents + Vibe-Trading use (sk-ws- keys: own endpoint)
        try:
            base = qwen_base_url(base_url)
        except ValueError as e:
            return TestResult(False, str(e))
        url = base + "/models"
    r = await http.get(url, headers=headers)
    res = _status_msg(r, f"{provider} key accepted")
    if not res.ok or provider != "qwen":
        return res
    # D233: the model list only proves the key is valid. Ask each chosen model for ONE token so a "model denied"
    # (403) shows here, at save time, instead of "connected" followed by failing daily runs.
    chosen = tuple(dict.fromkeys(models or (qwen_model("quick"), qwen_model("deep"))))
    for m in chosen:
        c = await http.post(
            base + "/chat/completions",
            headers=headers,
            json={"model": m, "max_tokens": 1, "messages": [{"role": "user", "content": "ok"}]},
        )
        if c.status_code != 200:
            body = c.text[:200].replace(key, "***")
            return TestResult(False, f"Key accepted but model {m} refused (HTTP {c.status_code}): {body}")
    return TestResult(True, f"{provider} key accepted · model(s) {', '.join(chosen)} answered")


async def _alpha_vantage(v: dict[str, str], http: httpx.AsyncClient) -> TestResult:
    r = await http.get(
        "https://www.alphavantage.co/query",
        params={"function": "GLOBAL_QUOTE", "symbol": "QQQ", "apikey": v["api_key"]},
    )
    if r.status_code != 200:
        return TestResult(False, f"HTTP {r.status_code}")
    body = r.json()
    if body.get("Global Quote"):  # Alpha Vantage answers this call for ANY key, so a typo cannot be detected here
        return TestResult(True, "Data request works (Alpha Vantage does not verify keys — double-check it)")
    msg = body.get("Error Message") or body.get("Information") or body.get("Note") or "No data returned"
    return TestResult(False, str(msg)[:200])


async def _fred(v: dict[str, str], http: httpx.AsyncClient) -> TestResult:
    r = await http.get(
        "https://api.stlouisfed.org/fred/series",
        params={"series_id": "GDP", "api_key": v["api_key"], "file_type": "json"},
    )
    return _status_msg(r, "Key accepted") if r.status_code != 400 else TestResult(False, "Key rejected")


async def _databento(v: dict[str, str], http: httpx.AsyncClient) -> TestResult:
    r = await http.get("https://hist.databento.com/v0/metadata.list_datasets", auth=(v["api_key"], ""))
    if r.status_code == 200 and "GLBX.MDP3" in r.text:
        return TestResult(True, "Key accepted (CME Globex GLBX.MDP3 available)")
    if r.status_code == 400 and "auth" in r.text:  # Databento: bad key → 400 auth_* (key = username, no password)
        return TestResult(False, "Key rejected (use the db-… API key)")
    return _status_msg(r, "Key accepted")


async def _discord(v: dict[str, str], http: httpx.AsyncClient) -> TestResult:
    url = v["webhook_url"]
    if not url.startswith(("https://discord.com/api/webhooks/", "https://discordapp.com/api/webhooks/")):
        return TestResult(False, "Not a Discord webhook URL")
    r = await http.get(url)  # GET returns webhook info and sends nothing
    return _status_msg(r, "Webhook valid") if r.status_code != 404 else TestResult(False, "Webhook not found")


async def _tunnel(v: dict[str, str], http: httpx.AsyncClient) -> TestResult:
    base = v["public_url"].rstrip("/")
    if not base.startswith("https://"):
        hint = f" — try https://{base}" if base and "://" not in base else ""
        return TestResult(False, f"Must start with https:// (TradingView only posts to 443/80){hint}")
    r = await http.get(f"{base}/api/health")
    if r.status_code == 200 and r.json().get("app") == "paytience":
        return TestResult(True, "Reachable from the internet — this is your webhook base URL")
    return TestResult(False, f"Not reachable or not {BRAND} (HTTP {r.status_code})")


async def _ngrok(v: dict[str, str], http: httpx.AsyncClient) -> TestResult:
    """D79: proves token + domain by starting the agent once (or reuses the running one). Secrets never returned."""
    from app import tunnel
    from app.settings import get_settings

    domain = tunnel.clean_domain(v["domain"])
    m = tunnel.ACTIVE
    if m is not None and m.state.mode == "ngrok" and m.state.domain == domain:
        return TestResult(True, f"ngrok is running · permanent URL https://{domain}")
    if m is not None:
        m._kill()  # frees the domain if the manager is retrying; it restarts on poke below
    try:
        ok, msg = await tunnel.verify_ngrok(get_settings().tools_dir, v["authtoken"], domain)
    except Exception as e:
        why = str(e).replace(v["authtoken"], "***")[
            :220
        ]  # D114: say WHY (blocked file, no internet…); token never shown
        return TestResult(False, f"Could not run ngrok: {type(e).__name__}: {why}")
    finally:
        if m is not None:
            m.poke()
    return TestResult(ok, msg)


async def _crosstrade(v: dict[str, str], http: httpx.AsyncClient) -> TestResult:
    r = await http.get("https://app.crosstrade.io/v1/api/tv/status", headers={"Authorization": f"Bearer {v['token']}"})
    if r.status_code == 200:
        return TestResult(True, "Key accepted · Tradovate link OK")
    err = (r.json() or {}).get("error", "") if r.content else ""
    return TestResult(False, f"HTTP {r.status_code} {err}".strip())


async def _vibetrading(v: dict[str, str], http: httpx.AsyncClient) -> TestResult:
    """D53: Vibe-Trading must be installed (.venv-vt) and its LLM key must work."""
    from app.bias.vibe_trading import executable
    from app.settings import get_settings

    if not executable(get_settings().vt_root).exists():
        return TestResult(False, "Vibe-Trading not installed — run start.py (or make vibetrading) once")
    p = v.get("llm_provider", "anthropic")
    if p in ("anthropic", "qwen"):
        mine = (qwen_model("quick", v.get("model", "")),)
        return await test_llm_key(p, v["api_key"], http, v.get("qwen_base_url", ""), mine)
    url = {"openrouter": "https://openrouter.ai/api/v1/key", "openai": "https://api.openai.com/v1/models"}[p]
    r = await http.get(url, headers={"Authorization": f"Bearer {v['api_key']}"})
    return _status_msg(r, f"{p} key accepted")


async def _github_updates(v: dict[str, str], http: httpx.AsyncClient) -> TestResult:
    """D88: read-only check that the token can see the repo (never returns the token)."""
    from app.updater import REPO

    r = await http.get(
        f"https://api.github.com/repos/{REPO}",
        headers={"Authorization": f"Bearer {v['token']}", "Accept": "application/vnd.github+json"},
    )
    return _status_msg(r, f"Token can read {REPO}")


TESTERS: dict[str, Tester] = {
    "github_updates": _github_updates,
    "vibetrading": _vibetrading,
    "crosstrade": _crosstrade,
    "alpha_vantage": _alpha_vantage,
    "fred": _fred,
    "databento": _databento,
    "discord": _discord,
    "tunnel": _tunnel,
    "ngrok": _ngrok,
}
