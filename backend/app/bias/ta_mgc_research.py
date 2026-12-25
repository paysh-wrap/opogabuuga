"""D84 / D252 TradingAgents research job: per enabled market (MNQ via QQQ, MGC via GLD) → one structured setup whose
levels are in the FUTURES price (the live price is put in the research context).

Reuses the existing TradingAgents connection (ta_runner / .venv-ta subprocess). No key = "AI key not connected" and
nothing runs. Each report + setup is stored in the bias ledger as a BiasDecision with proxy `<proxy>.RS` (like
backfill `QQQ.BF`: never counted toward the live accuracy proof). `reasoning` holds JSON {"setup", "report", "error"}.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.bias.tradingagents_adapter import TradingAgentsAdapter
from app.models import ApiCredential, Bar, BiasDecision

RETRY_EVERY_MIN = 30
NOT_CONNECTED = "AI key not connected"
PRICE_MAX_AGE = timedelta(hours=24)


def research_proxy(cfg_proxy: str) -> str:
    return f"{cfg_proxy}.RS"  # BiasDecision.proxy is 8 chars: GLD.RS


def futures_price(s: Session, symbol: str, now: datetime) -> Decimal | None:
    """Close of the newest stored 1-minute bar (at most 24 h old) of the futures market itself; None = no price."""
    row = s.execute(
        select(Bar)
        .where(Bar.symbol == symbol, Bar.tf == "1", Bar.close_time <= now, Bar.close_time > now - PRICE_MAX_AGE)
        .order_by(Bar.close_time.desc())
        .limit(1)
    ).scalar_one_or_none()
    return None if row is None else row.c


def connected(s: Session) -> bool:
    return s.execute(select(ApiCredential.id).where(ApiCredential.provider == "tradingagents")).first() is not None


def latest(s: Session, cfg_proxy: str, sess: date) -> BiasDecision | None:
    return s.execute(
        select(BiasDecision)
        .where(BiasDecision.proxy == research_proxy(cfg_proxy), BiasDecision.session_date == sess)
        .order_by(BiasDecision.id.desc())
        .limit(1)
    ).scalar_one_or_none()


def payload(row: BiasDecision | None) -> dict[str, Any] | None:
    if row is None:
        return None
    try:
        d = json.loads(row.reasoning)
    except ValueError:
        return {"error": "stored research unreadable"}
    return d if isinstance(d, dict) else {"error": "stored research unreadable"}


def research_due(now_et: datetime, at: str, last_try: str | None, done: bool, until: str) -> bool:
    """Weekdays from `at` (02:45 ET); once a day. A failed run (no row yet) retries every 30 min until `until`."""
    h, m = (int(x) for x in at.split(":"))
    uh, um = (int(x) for x in until.split(":"))
    if (
        done
        or now_et.weekday() >= 5
        or (now_et.hour, now_et.minute) < (h, m)
        or (now_et.hour, now_et.minute) >= (uh, um)
    ):
        return False
    if last_try is None:
        return True
    return now_et - datetime.fromisoformat(last_try) >= timedelta(minutes=RETRY_EVERY_MIN)


async def run_research(
    s: Session,
    ta: TradingAgentsAdapter,
    vault: Any,
    rules: Any,
    clock: Any,
    sess: date,
    notify: Any,
    market: str,
    price: Decimal,
    context: dict[str, Any] | None = None,
    calendar: list[str] | None = None,
) -> str:
    """One research run for one market: 'NOT_CONNECTED' | 'ERROR' | 'STORED'. A missing key or a runner failure never
    raises."""
    proxy = rules.instrument(market).bias_proxy
    cred = s.execute(select(ApiCredential).where(ApiCredential.provider == "tradingagents")).scalar_one_or_none()
    if cred is None:
        return "NOT_CONNECTED"
    s.commit()  # SQLite has ONE writer: never hold a write transaction across a TradingAgents run
    err, setup, report, version = "", None, "", ""
    ctx = {**(context or {}), "futures_symbol": market, "futures_price": str(price), "calendar": calendar or []}
    try:
        env = TradingAgentsAdapter.env_for(vault.open(cred.ciphertext), None)
        res = await ta.research(proxy, sess, env, market, ctx)
    except (ValueError, KeyError) as e:
        res, err = None, f"credentials: {type(e).__name__}"
    if res is not None:
        if res.ok:
            setup, report, version = (
                res.data.get("setup"),
                str(res.data.get("report", "")),
                str(res.data.get("version", "")),
            )
        else:
            err = str(res.data.get("error", "research failed"))[:300]
    side = str((setup or {}).get("side", "")).upper() if isinstance(setup, dict) else ""
    conf = (setup or {}).get("confidence") if isinstance(setup, dict) else None
    label = f"{side or 'ERR'} {conf if isinstance(conf, int) else '-'}"
    s.add(
        BiasDecision(
            session_date=sess,
            proxy=research_proxy(proxy),
            raw_rating=label[:32],
            mapped="NEUTRAL" if not err else "NO_TRADE",
            reasoning=json.dumps({"setup": setup, "error": err, "report": report[:15000]})[:20000],
            version=version,
        )
    )
    audit.record(s, clock, "bias", "ta_mgc.research", research_proxy(proxy), {"label": label, "error": err[:200]})
    if err:
        notify("warn", f"TradingAgents {market} research failed", err[:200])
    s.commit()
    return "ERROR" if err else "STORED"
