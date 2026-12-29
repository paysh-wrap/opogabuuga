"""FastAPI app factory."""

from __future__ import annotations

import asyncio
import contextlib
import os
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import datetime
from decimal import Decimal
from typing import Any

import structlog
from fastapi import FastAPI, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from starlette.types import Scope

from app.api.ai_ledger import router as ai_ledger_router
from app.api.ankh_setup import router as ankh_setup_router
from app.api.automation import router as automation_router
from app.api.backtest import router as backtest_router
from app.api.beast_clients import router as beast_clients_router
from app.api.dashboard import router as dashboard_router
from app.api.dev import DevTokenMiddleware
from app.api.dev import router as dev_router
from app.api.gate import router as gate_router
from app.api.income import router as income_router
from app.api.insights import router as insights_router
from app.api.journal import router as journal_router
from app.api.lab import router as lab_router
from app.api.live import router as live_router
from app.api.logs import router as logs_router
from app.api.market import router as market_router
from app.api.notifications import router as notifications_router
from app.api.orderflow import router as orderflow_router
from app.api.orders import router as orders_router
from app.api.payouts import router as payouts_router
from app.api.plan import router as plan_router
from app.api.replay import router as replay_router
from app.api.research import router as research_router
from app.api.risk import router as risk_router
from app.api.routes import http_client, router
from app.api.signals import router as signals_router
from app.api.strategy_gates import router as strategy_gates_router
from app.api.system import router as system_router
from app.api.updates import router as updates_router
from app.api.webhook import router as webhook_router
from app.auth import SESSION_COOKIE, RateLimiter, resolve_session
from app.automation.controller import Controller
from app.bias.tradingagents_adapter import TradingAgentsAdapter
from app.brand import BRAND
from app.clock import Clock, SystemClock
from app.config import load_rules
from app.db import Base, make_engine, make_sessionmaker
from app.engine.market_state import MarketStateStore
from app.events import EventBus
from app.execution.adapters.router import RoutingAdapter
from app.execution.adapters.sim import SimAdapter, SimInstrument
from app.execution.order_manager import OrderManager
from app.risk.holder import RulesHolder
from app.settings import Settings, get_settings
from app.signals.service import no_calendar
from app.signals.stats import StatsCache
from app.webhook.service import SlidingWindow, WebhookStats
from app.ws import Hub

log = structlog.get_logger()

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'self'; connect-src 'self' ws: wss:; img-src 'self' data:; "
    "font-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'",
}


def _order_flow_patterns(app: FastAPI, s: Session, now: datetime) -> None:
    """D253: every weekday the Order Flow Lab re-reads all finished signals and alerts on a NEW finding (read-only)."""
    from app.automation import state as stt
    from app.lab import order_flow as OFL

    st = app.state
    try:
        r = st.rules.rules
        finds = OFL.report(s, r, now)["findings"]
        known = (stt.get_setting(s, "lab.order_flow_patterns") or {}).get("keys", [])
        for f in finds:
            if OFL.finding_key(f) not in known:
                st.controller.notify("info", "Lab: new Order Flow pattern", f)
        keys = sorted({*known, *map(OFL.finding_key, finds)})
        stt.set_setting(s, "lab.order_flow_patterns", {"at": now.isoformat(), "keys": keys}, now)
        s.commit()
    except Exception as e:  # read-only analysis: a failure is shown, it never touches trading
        s.rollback()
        log.exception("lab.order_flow_patterns_failed")
        st.controller.notify("warn", "Lab: Order Flow pattern check failed", type(e).__name__)


async def _gamma_levels(app: FastAPI, s: Session, now: datetime) -> None:
    """D256: the gamma levels known before today's open, for the Lab only. No trading code reads them."""
    from app.lab import creamer as CR

    try:
        await CR.store_gamma(s, now)
        s.commit()
    except Exception as e:  # a label is missing for today; trading is not affected
        s.rollback()
        log.exception("lab.gamma_levels_failed")
        app.state.controller.notify("info", "Lab: no gamma levels for today", type(e).__name__)


async def _nightly(app: FastAPI, s: Session, now: datetime) -> None:
    """Weekdays at schedule.nightly_backtest (17:15 ET): self-review backtest of recent sessions → Lab."""
    from app.automation import state as stt
    from app.backtest.nightly import nightly
    from app.clock import parse_hhmm, session_date, to_et

    st = app.state
    local, sess = to_et(now), session_date(now)
    if local.weekday() >= 5 or local.time() < parse_hhmm(st.rules.rules.schedule.nightly_backtest):
        return
    if local.time() >= parse_hhmm(st.rules.rules.session.reopen):
        return
    if stt.get_setting(s, "job.nightly.session") == sess.isoformat():
        return
    stt.set_setting(s, "job.nightly.session", sess.isoformat(), now)  # mark first: one attempt per session
    s.commit()
    await _gamma_levels(app, s, now)
    _order_flow_patterns(app, s, now)
    st.bus.job("nightly", "scheduled", "Nightly self-review backtest", "running", 0)
    try:
        await nightly(app, s, now)
        from app.lab.cycle import auto_rollback, shadow_check

        report = {"shadow": await shadow_check(app, s, now), "rollback": auto_rollback(app, s, now)}
    finally:
        st.bus.job("nightly", "scheduled", "Nightly self-review backtest", "done", 100)
    stt.set_setting(s, "lab.last_nightly", {"at": now.isoformat(), **report}, now)
    s.commit()


async def _lab(app: FastAPI, s: Session, now: datetime) -> None:
    """§17: approved Lab changes apply at the 18:00 reset (never mid-session); the challenger search runs weekly."""
    from app.automation import state as stt
    from app.clock import parse_hhmm, session_date, to_et
    from app.lab.cycle import apply_approved, run_cycle
    from app.payouts.service import due, week_key

    st = app.state
    sched = st.rules.rules.schedule
    local, sess = to_et(now), session_date(now)
    if (
        local.time() >= parse_hhmm(sched.reconcile_reset)
        and stt.get_setting(s, "job.lab_apply.session") != sess.isoformat()
    ):
        stt.set_setting(s, "job.lab_apply.session", sess.isoformat(), now)
        s.commit()
        if apply_approved(s, st.rules.base, st.clock):
            st.rules.refresh(s)
    if due(now, sched.lab_cycle, stt.get_setting(s, "job.lab_cycle.week")):  # type: ignore[arg-type]
        stt.set_setting(s, "job.lab_cycle.week", week_key(now), now)  # mark first: one attempt per week
        s.commit()
        st.bus.job("lab-cycle", "lab", "Strategy Lab weekly search", "running", 0)
        try:
            report = await run_cycle(app, s, now)
        finally:
            st.bus.job("lab-cycle", "lab", "Strategy Lab weekly search", "done", 100)
        stt.set_setting(s, "lab.last_cycle", {"at": now.isoformat(), "report": report}, now)
        s.commit()


async def _eod(app: FastAPI, s: Session, now: datetime) -> None:
    """Weekdays at schedule.eod_update (after the 16:44 hard flat): EOD accounts trail their MLL once."""
    from app.automation import state as stt
    from app.clock import parse_hhmm, session_date, to_et

    st = app.state
    local, sess = to_et(now), session_date(now)
    if local.weekday() >= 5 or local.time() < parse_hhmm(st.rules.rules.schedule.eod_update):
        return
    if local.time() >= parse_hhmm(st.rules.rules.session.reopen):
        return  # after the reopen it is already the next session
    if stt.get_setting(s, "job.eod.session") == sess.isoformat():
        return
    await st.controller.eod_all()
    stt.set_setting(s, "job.eod.session", sess.isoformat(), now)
    s.commit()


async def _inactivity(app: FastAPI, s: Session, now: datetime) -> None:
    """Once per session: alert accounts with no trade for behavior.inactivity_alert_days (§10)."""
    from sqlalchemy import select

    from app.automation import state as stt
    from app.clock import session_date
    from app.models import Account
    from app.phases.phase_engine import inactivity_alert

    sess = session_date(now).isoformat()
    if stt.get_setting(s, "job.inactivity.session") == sess:
        return
    stt.set_setting(s, "job.inactivity.session", sess, now)
    s.commit()
    days = app.state.rules.rules.behavior.inactivity_alert_days
    for a in s.execute(select(Account).where(Account.closed_by_firm.is_(False))).scalars():
        if inactivity_alert(a.last_trade_at or a.stage_started_at, now, days):
            app.state.controller.notify(
                "warn", "Inactivity alert", f"{a.label or a.id}: no trade for {days}+ days", "inactivity"
            )


async def _daily_bias(app: FastAPI, s: Session, now: datetime) -> None:
    from app.automation import state as stt
    from app.bias import service as bias
    from app.clock import session_date
    from app.crypto import Vault

    st = app.state
    sess = session_date(now)
    last = stt.get_setting(s, "job.bias.session")
    if not bias.due(now, st.rules.rules.schedule.bias, last, sess):  # type: ignore[arg-type]
        # D78: already ran today, but a proxy failed → retry every 30 min until 09:25 ET (never silent)
        if last != sess.isoformat() or not bias.retry_due(
            now,
            str(stt.get_setting(s, "job.bias.retry") or "") or None,
            bool(bias.missing_proxies(s, st.rules.rules, sess)),
        ):
            return
        stt.set_setting(s, "job.bias.retry", now.isoformat(), now)
    vault = Vault(st.settings.master_key.get_secret_value())
    await bias.run_bias(
        s,
        st.ta,
        vault,
        st.rules.rules,
        st.clock,
        sess,
        st.controller.notify,
    )
    stt.set_setting(s, "job.bias.session", sess.isoformat(), now)
    s.commit()


async def _of_ta_advisor(app: FastAPI, s: Session, now: datetime) -> None:
    """D109: Order Flow TradingAgents advisor — the existing bias job for the Order Flow markets, once per session
    at ta_advisor_lead_min before the first Order Flow entry window (ET). Failure = no advice (never blocks)."""
    from app.automation import state as stt
    from app.bias import of_advisor as ofa
    from app.bias import service as bias
    from app.clock import session_date
    from app.crypto import Vault

    st = app.state
    r = st.rules.rules
    sess = session_date(now)
    if not ofa.due(now, r, stt.get_setting(s, "job.of_ta.session"), sess):  # type: ignore[arg-type]
        return
    stt.set_setting(s, "job.of_ta.session", sess.isoformat(), now)
    s.commit()
    try:
        await bias.run_bias(
            s,
            st.ta,
            Vault(st.settings.master_key.get_secret_value()),
            r,
            st.clock,
            sess,
            st.controller.notify,
            only=ofa.proxies(r),
        )
    except Exception as e:  # advisory only: a failure means no advice, never a trading block (§1.8: logged + notified)
        s.rollback()
        log.warning("of_ta_advisor.failed", error=type(e).__name__)
        st.controller.notify("warn", "Order Flow AI advisor: no advice today", type(e).__name__)
    ofa.record(s, r, st.clock, sess)


async def _ar_pre_session(app: FastAPI, s: Session, now: datetime) -> None:
    """D160 / D176: TradingAgents bias runs 4 h / 1 h / 30 min (plan file) before the 09:30 ET open for every strategy
    (advice only, never a gate). Reuses the bias job (ledger rows); no key / failure = NO_CALL shown as advice status."""
    from app.automation import state as stt
    from app.bias import ar_pre_session as arp
    from app.bias import service as bias
    from app.clock import session_date
    from app.crypto import Vault

    st = app.state
    r = st.rules.rules
    sess = session_date(now)
    for minutes, _at in arp.run_times(r):
        key = f"job.ar_pre.{minutes}"
        if not arp.due(now, r, minutes, stt.get_setting(s, key), sess):  # type: ignore[arg-type]
            continue
        stt.set_setting(s, key, sess.isoformat(), now)
        s.commit()
        failed = None
        try:
            await asyncio.wait_for(
                bias.run_bias(
                    s,
                    st.ta,
                    Vault(st.settings.master_key.get_secret_value()),
                    r,
                    st.clock,
                    sess,
                    st.controller.notify,
                    only=sorted({r.instrument(x).bias_proxy for x in arp.markets(r)}),
                    refresh=True,
                ),
                timeout=arp.RUN_TIMEOUT_S,
            )
        except (TimeoutError, Exception) as e:  # advisory only (§1.8: logged + notified); the card shows NO_CALL
            s.rollback()
            failed = f"run failed ({type(e).__name__})"
            log.warning("ar_pre_session.failed", error=type(e).__name__)
            st.controller.notify("warn", "AR pre-session AI bias: no call", failed)
        arp.record_run(s, r, st.clock, sess, minutes, failed)


async def _ta_mgc_research(app: FastAPI, s: Session, now: datetime) -> None:
    """D84 / D252: the research setups of the "TradingAgents" strategy, one per enabled market (MNQ and MGC). Off
    unless the button is on; no key or no live futures price = nothing runs (retried on the next tick)."""
    from app.automation import state as stt
    from app.bias import service as bias
    from app.bias import ta_mgc_research as tr
    from app.clock import session_date, to_et
    from app.crypto import Vault

    st = app.state
    r = st.rules.rules
    if not r.strategy.ai_duo:
        return
    cfg, sess = r.strategy.ta_mgc_cfg, session_date(now)
    for market in r.strategy.ai_duo_cfg.markets:
        proxy = r.instrument(market).bias_proxy
        row = tr.latest(s, proxy, sess)
        done = row is not None and not (tr.payload(row) or {}).get("error")
        key = f"job.ta_research.try.{market}"
        last = str(stt.get_setting(s, key) or "") or None
        if not tr.research_due(to_et(now), cfg.research_at, last, done, r.strategy.ai_duo_cfg.window_for(market)[1]):
            continue
        if not tr.connected(s):
            return
        price = tr.futures_price(s, market, now)
        if price is None:
            continue
        stt.set_setting(s, key, to_et(now).isoformat(), now)
        cal = [f"{e.at.isoformat()} {e.title}" for e in (st.calendar(sess) or [])]
        await tr.run_research(
            s,
            st.ta,
            Vault(st.settings.master_key.get_secret_value()),
            r,
            st.clock,
            sess,
            st.controller.notify,
            market,
            price,
            context={"openbb": bias.openbb_context(st).get(market)},
            calendar=cal,
        )


async def _refresh_calendar(app: FastAPI, s: Session, now: datetime) -> None:
    """Fetch the week's USD high-impact events when missing or older than 4 h. Failure → banner; trading stays
    blocked only if the session date isn't covered (no data = no trading, §15)."""
    from datetime import timedelta

    from app.automation import state as stt
    from app.econ_calendar.forexfactory import CalendarError, CalendarStore, fetch

    store = app.state.calendar
    if not isinstance(store, CalendarStore):
        return
    if store.fetched_at is not None and now - store.fetched_at < timedelta(hours=4):
        return
    try:
        store.set(await fetch(app.state.http), now)
    except CalendarError as e:
        store.error = str(e)
        app.state.controller.notify("error", "Economic calendar fetch failed", str(e))
        return
    stt.set_setting(s, "calendar.cache", store.to_json(), now)
    s.commit()


def _ta_update_notice(app: FastAPI, s: Session, now: datetime) -> None:
    """D234: the launch auto-install of TradingAgents failed -> ONE banner/bell notification per attempt (never silent,
    never blocks anything: TradingAgents is advice only). The launcher runs before / beside the app, so this polls."""
    from app.automation import state as stt
    from app.bias.ta_updater import app_status

    status = app_status(app.state.ta.python_bin)
    err, attempt = status.get("last_error"), status.get("last_attempt")
    if not err or not attempt or stt.get_setting(s, "job.ta_update.notified") == attempt:
        return
    stt.set_setting(s, "job.ta_update.notified", attempt, now)
    s.commit()
    kept = (
        f"keeping {status['installed_commit'][:10]}"
        if status.get("installed_commit")
        else "TradingAgents not installed"
    )
    app.state.controller.notify("warn", "TradingAgents auto-update failed", f"{err[:240]} ({kept})", "ta_update")


async def _scheduler(app: FastAPI) -> None:
    """In-process jobs (one app process). Each job runs once per period; failures never silent."""
    from app.automation import state as stt
    from app.clock import session_date
    from app.payouts.service import due, session_check, session_due, week_key, weekly_check

    st = app.state
    while True:
        try:
            now = st.clock.now()
            pc = st.rules.rules.payouts
            with st.sessionmaker() as s:
                if pc.frequency == "weekly" and due(now, pc.check_time, stt.get_setting(s, "job.payouts.week")):  # type: ignore[arg-type]
                    await weekly_check(s, st.controller, st.rules, now)
                    stt.set_setting(s, "job.payouts.week", week_key(now), now)
                    s.commit()
                elif pc.frequency == "every_n_sessions" and session_due(  # D65
                    now,
                    pc.session_check_time,
                    stt.get_setting(s, "job.payouts.day"),  # type: ignore[arg-type]
                ):
                    await session_check(s, st.controller, st.rules, now)
                    stt.set_setting(s, "job.payouts.day", session_date(now).isoformat(), now)
                    s.commit()
                await _refresh_calendar(app, s, now)
                await _inactivity(app, s, now)
                _ta_update_notice(app, s, now)
                await _daily_bias(app, s, now)
                await _of_ta_advisor(app, s, now)
                await _ar_pre_session(app, s, now)
                await _ta_mgc_research(app, s, now)
                await _eod(app, s, now)
                await _nightly(app, s, now)
                await _lab(app, s, now)
        except Exception as e:  # never silent (§1.8)
            log.error("scheduler.error", error=type(e).__name__)
            st.controller.notify("error", "Scheduled job failed", type(e).__name__)
        await asyncio.sleep(30)


async def watchdog_once(app: FastAPI) -> None:
    """One wall-clock safety pass (flat time, hard flat, news, MLL monitor, stuck exits) on the injected clock."""
    from app.clock import session_date

    st = app.state
    try:
        events = st.calendar(session_date(st.clock.now()))
    except Exception as e:  # calendar trouble must not skip the flatten checks
        events = None
        log.error("watchdog.calendar_error", error=type(e).__name__)
        st.controller.notify("error", "Watchdog could not read the news calendar", type(e).__name__)
    await st.controller.watchdog_tick(events)
    gap = getattr(st, "ankh_gap", None)
    if gap is not None:
        try:  # only when AnkhReflect is the saved bridge
            if _ankh_saved(app):
                gap.check(st.clock.now(), st.ankh_link.connected)
        except Exception as e:
            log.error("watchdog.ankh_gap_error", error=type(e).__name__)
    from app.signals import recovery

    try:  # lost signals: replay unprocessed heartbeats, flag a missed NOISE check minute (never silent)
        await recovery.reprocess_unprocessed(app)
        recovery.alert_missed_checks(app)
    except Exception as e:
        log.error("watchdog.replay_error", error=type(e).__name__)
        st.controller.notify("error", "Lost-signal check failed", type(e).__name__)
    link = getattr(st, "ankh_link", None)
    if link is not None and link.connected:  # D244: same leftover check on every pass, last so it delays nothing
        await _leftover_sweep(app)


def _cred_fields(app: FastAPI, provider: str) -> dict[str, Any] | None:
    from sqlalchemy import select

    from app.crypto import Vault
    from app.models import ApiCredential

    with app.state.sessionmaker() as s:
        cred = s.execute(select(ApiCredential).where(ApiCredential.provider == provider)).scalar_one_or_none()
    if cred is None:
        return None
    return Vault(app.state.settings.master_key.get_secret_value()).open(cred.ciphertext)


def _ankh_saved(app: FastAPI) -> bool:
    from sqlalchemy import select

    from app.models import ApiCredential

    with app.state.sessionmaker() as s:
        return s.execute(select(ApiCredential.id).where(ApiCredential.provider == "ankhreflect")).first() is not None


def _wire_discord(app: FastAPI, settings: Any) -> None:
    """Discord alerts: OFF until a webhook URL is saved on Connections → Discord (stored encrypted)."""
    from app.discord_alerts import AnkhGapMonitor, DiscordAlerter, parse_hhmm

    def url() -> str | None:
        return ((_cred_fields(app, "discord") or {}).get("webhook_url") or "").strip() or None

    alerter = DiscordAlerter(url, cooldown_s=settings.discord_alert_cooldown_s)
    app.state.discord = alerter
    app.state.bus.forward = alerter.forward
    start, end = settings.ankh_gap_window.split("-")
    app.state.ankh_gap = AnkhGapMonitor(
        lambda lv, t, b, k: app.state.controller.notify(lv, t, b, k),
        after_s=settings.ankh_gap_alert_s,
        window_start=parse_hhmm(start),
        window_end=parse_hhmm(end),
        tz=settings.ankh_gap_tz,
    )


def _ankh_secret(app: FastAPI) -> str | None:
    from sqlalchemy import select

    from app.crypto import Vault
    from app.models import ApiCredential

    with app.state.sessionmaker() as s:
        cred = s.execute(select(ApiCredential).where(ApiCredential.provider == "ankhreflect")).scalar_one_or_none()
    if cred is None:
        return None
    return Vault(app.state.settings.master_key.get_secret_value()).open(cred.ciphertext).get("token") or None


async def ankh_session(app: FastAPI, ws: WebSocket) -> None:
    import hmac
    import json

    from app.execution.adapters.ankhreflect import MAX_FRAME_BYTES, HistoryTooLarge
    from app.execution.adapters.base import BrokerError

    link = app.state.ankh_link
    await ws.accept()
    try:
        first = await asyncio.wait_for(ws.receive_text(), 10)
        hello = json.loads(first) if len(first) <= MAX_FRAME_BYTES else {}
    except (TimeoutError, ValueError, WebSocketDisconnect):
        await _close(ws, 4400)
        return
    if not isinstance(hello, dict) or hello.get("type") != "hello":
        await _close(ws, 4400)
        return
    secret = _ankh_secret(app)
    if secret is None:
        await _close(ws, 4403)
        return
    if not hmac.compare_digest(str(hello.get("token", "")).encode(), secret.encode()):
        log.warning("ankh.bad_token")
        await _close(ws, 4401)
        return
    accounts = hello.get("accounts") if isinstance(hello.get("accounts"), list) else []
    iid = hello.get("instanceId")
    replaced = link.replaced
    session = link.attach(
        ws.send_text,
        str(hello.get("version", "")),
        accounts,
        instance_id=iid if isinstance(iid, str) else None,
        close=lambda code: _close(ws, code),
    )
    if not session:
        log.warning("ankh.second_addon_refused")
        await _close(ws, 4409)
        return
    if link.replaced != replaced:
        log.info("ankh.same_instance_replaced")  # its old socket was closed with 4410; pending mutations unconfirmed
    log.info("ankh.connected", version=link.version, accounts=len(link.accounts))
    app.state.controller.notify("info", "AnkhReflect connected", f"add-on {link.version}", "broker")
    pinger = asyncio.create_task(link.ping_loop(session))  # app -> add-on health check (pong gives addon_rtt_ms)
    sweep = asyncio.create_task(_leftover_sweep(app))  # D244: first snapshot after (re)connect
    try:
        while True:
            text = await ws.receive_text()
            if len(text) > MAX_FRAME_BYTES:  # never skipped silently: close so the add-on reconnects (+ history)
                log.error("ankh.frame_too_large", size=len(text))
                _big_frame_notice(app, "AnkhReflect frame too large")
                await _close(ws, 1009)
                break
            try:
                link.on_frame(text, session)
            except HistoryTooLarge:
                log.error("ankh.history_too_large")
                _big_frame_notice(app, "AnkhReflect history too large")
                await _close(ws, 1009)
                break
            except BrokerError as e:
                log.error("ankh.bad_frame", error=str(e)[:200])
    except WebSocketDisconnect:
        pass
    finally:
        pinger.cancel()
        sweep.cancel()
        if link.detach(session):  # False when a newer add-on session already replaced this one
            log.error("ankh.disconnected")  # §1.8: never silent; live calls now fail closed
            app.state.controller.notify(
                "error",
                "AnkhReflect disconnected",
                "New live entries are refused until the add-on reconnects.",
                "broker",
            )
        else:
            log.info("ankh.old_session_closed")


async def _leftover_sweep(app: FastAPI) -> None:
    """D244: cancel AR- stop/target orders left working on a flat account (never raises; logged + notified)."""
    from app.execution.adapters.ankhreflect import sweep_leftover_protective

    lock = getattr(app.state, "ankh_sweep_lock", None)
    if lock is None:
        lock = app.state.ankh_sweep_lock = asyncio.Lock()
    if lock.locked():  # one sweep at a time: two would race on the same cancels and report false failures
        return
    try:
        async with lock:
            await sweep_leftover_protective(
                app.state.ankh_link,
                lambda lv, t, b, k: app.state.controller.notify(lv, t, b, k),
                getattr(app.state, "ankh_leftover_confirm_s", 2.0),
            )
    except Exception as e:  # pragma: no cover - the sweep itself never raises
        log.error("ankh.leftover_sweep_error", error=type(e).__name__)


def _big_frame_notice(app: FastAPI, title: str) -> None:
    """Notify once per 10 min: a frame that is always too big would otherwise notify on every reconnect."""
    now = time.monotonic()
    last = getattr(app.state, "ankh_big_frame_at", None)
    if last is None or now - last >= 600:
        app.state.ankh_big_frame_at = now
        app.state.controller.notify("error", title, "Closed the connection; the add-on reconnects.", "broker")


async def _close(ws: WebSocket, code: int) -> None:
    with contextlib.suppress(RuntimeError):
        await ws.close(code=code)


async def _watchdog(app: FastAPI) -> None:
    interval = app.state.settings.watchdog_interval_s
    while True:
        try:
            await watchdog_once(app)
        except Exception as e:  # never silent (§1.8)
            log.error("watchdog.error", error=type(e).__name__)
            app.state.controller.notify("error", "Safety watchdog failed", type(e).__name__)
        await asyncio.sleep(interval)


BROKER_BRIDGES = ("crosstrade", "ankhreflect")  # D194: exactly one may be saved for live orders


def _start_live(app: FastAPI) -> list[asyncio.Task[None]]:
    """Attach the saved broker bridge (CrossTrade or AnkhReflect, D194) for non-paper accounts (D186: no server flag
    any more). Orders still need the full Live-Readiness Checklist (re-checked every 30 s; any failure → live orders refused)."""
    import types

    from sqlalchemy import select

    from app.api.live import live_inputs
    from app.crypto import Vault
    from app.execution.adapters.ankhreflect import AnkhReflectAdapter
    from app.execution.adapters.crosstrade import CrossTradeAdapter
    from app.models import Account, ApiCredential
    from app.risk.live_gate import live_allowed

    st = app.state
    with st.sessionmaker() as s:
        creds = {
            c.provider: c
            for c in s.execute(select(ApiCredential).where(ApiCredential.provider.in_(BROKER_BRIDGES))).scalars()
        }
        accts = {a.broker_account_id for a in s.execute(select(Account).where(Account.is_sim.is_(False))).scalars()}
    if len(creds) > 1:  # D194: never ambiguous which bridge sends orders → attach none, banner + log
        log.error("live.two_bridges", bridges=sorted(creds))
        st.controller.notify(
            "error",
            "Two broker bridges saved",
            "CrossTrade and AnkhReflect are both saved. Remove one on the Connections page; "
            "no live broker is attached.",
            "broker",
        )
        return []
    cred = next(iter(creds.values()), None)
    if cred is None:
        log.warning("live.no_broker_bridge")
        return []
    tv = {k: v.tv_symbol for k, v in st.rules.rules.instruments.items()}
    from app.clock import session_date
    from app.contracts import order_contract

    def contract_for(sym: str) -> str:
        """Real futures contract for orders (MGCZ6), never the continuous chart symbol (MGC1!)."""
        inst = st.rules.rules.instruments[sym]
        c = order_contract(sym, inst.contract, session_date(st.clock.now()))
        if c is None:
            from app.execution.adapters.base import BrokerError

            raise BrokerError(f"{sym}: no futures contract configured; refusing to send a continuous symbol")
        return c

    if cred.provider == "ankhreflect":
        ct: Any = AnkhReflectAdapter(st.ankh_link, tv, contract_for=contract_for)
    else:
        token = Vault(st.settings.master_key.get_secret_value()).open(cred.ciphertext).get("token", "")
        ct = CrossTradeAdapter(token, st.http, tv, contract_for=contract_for)
    flag = st.live_flag  # D186: shared with /api/health and the Lab (PAPER until the checklist passes)
    st.controller.adapter.set_live(ct, accts, lambda: flag["ok"])
    st.controller.adapter.start()

    async def gate_loop() -> None:
        req = types.SimpleNamespace(app=app)
        while True:
            try:
                with st.sessionmaker() as s:
                    flag["ok"] = live_allowed(await live_inputs(req, s))  # type: ignore[arg-type]
            except Exception as e:  # never silent; fail closed
                flag["ok"] = False
                log.error("live.gate_error", error=type(e).__name__)
            await asyncio.sleep(30)

    async def fills_loop() -> None:
        while True:
            try:
                await st.controller.process_live_fills()
            except Exception as e:
                log.error("live.fills_error", error=type(e).__name__)
                st.controller.notify("error", "Live fill processing failed", type(e).__name__)
            await st.controller.adapter.wait_fill(2)  # wakes at once on a pushed fill; 2 s stays as the backstop

    return [asyncio.create_task(gate_loop()), asyncio.create_task(fills_loop())]


def _start_tunnel(app: FastAPI) -> None:
    """D79: ngrok static domain if saved, else a visible Cloudflare quick-tunnel fallback (desktop app)."""
    from app import tunnel
    from app.connections import service as conn_service
    from app.crypto import Vault

    def creds() -> dict[str, str] | None:
        try:
            vault = Vault(app.state.settings.master_key.get_secret_value())
            with app.state.sessionmaker() as s:
                return conn_service.credentials(s, vault, "ngrok")
        except Exception as e:
            log.error("tunnel.credentials_unreadable", error=type(e).__name__)
            return None

    tunnel.ACTIVE = tunnel.TunnelManager(app.state.settings.tools_dir, creds, app.state.bus.notify)
    tunnel.ACTIVE.start()


def create_app(settings: Settings | None = None, clock: Clock | None = None) -> FastAPI:
    settings = settings or get_settings()
    rules = load_rules(settings.rules_path)
    engine = make_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if settings.database_url.startswith("sqlite"):
            settings_db_dir = settings.database_url.removeprefix("sqlite:///")
            if settings_db_dir and settings_db_dir != ":memory:":
                from pathlib import Path

                Path(settings_db_dir).parent.mkdir(parents=True, exist_ok=True)
        Base.metadata.create_all(engine)  # Alembic owns migrations; this is a no-op on a migrated DB
        from datetime import timedelta

        from sqlalchemy import select

        from app.engine.market_state import rebuild
        from app.models import Event
        from app.risk.settings_store import make_order_flow_main

        try:  # D252: once per install, before the rules are loaded
            with app.state.sessionmaker() as s:
                if make_order_flow_main(s, app.state.rules.base, app.state.clock):
                    log.info("migration.d252", order_flow="main")
        except Exception as e:  # never silent (§1.8); not marked done, so the next start tries again
            log.error("migration.d252_failed", error=type(e).__name__, detail=str(e)[:200])
        with app.state.sessionmaker() as s:
            app.state.rules.refresh(s)
        if app.state.rules.error:
            log.error("rules.invalid", error=app.state.rules.error)
        app.state.bus.bind(asyncio.get_running_loop())
        app.state.controller.load_accounts()
        since = app.state.clock.now() - timedelta(days=2)
        with app.state.sessionmaker() as s:
            rows = [(e.symbol, e.payload) for e in s.execute(select(Event).where(Event.bar_time >= since)).scalars()]
        log.info("market_state.rebuilt", events=rebuild(app.state.market, rows))
        app.state.http = http_client(settings.http_timeout_s)
        log.info("paytience.start", mode="PAPER")  # D186: LIVE only once the full checklist passes (gate loop)
        bg = _start_live(app)
        note = os.environ.pop("PAYTIENCE_RESTART_NOTE", "")
        if note:  # the desktop watchdog relaunched us after a crash; we start paused/disarmed like any fresh start
            log.error("paytience.restarted_after_crash", note=note)
            app.state.controller.notify(
                "error",
                f"{BRAND} restarted after a crash",
                f"{note}. Everything is paused; re-arm yourself.",
                "restart",
            )
        try:  # restart recovery: rebuild order management from the stored open trades + broker positions
            await app.state.controller.recover_open_trades()
        except Exception as e:  # never silent (§1.8)
            log.error("recovery.failed", error=type(e).__name__)
            app.state.controller.notify("error", "Restart recovery failed", type(e).__name__, "restart")
        try:
            from app.signals import recovery

            await recovery.reprocess_unprocessed(app)
        except Exception as e:
            log.error("recovery.replay_failed", error=type(e).__name__)
            app.state.controller.notify("error", "Lost-signal replay failed", type(e).__name__, "replay")
        from app.econ_calendar.forexfactory import CalendarStore

        with app.state.sessionmaker() as s:
            from app.automation.state import get_setting

            cached = get_setting(s, "calendar.cache")
        app.state.calendar = CalendarStore.from_json(cached) if isinstance(cached, dict) else CalendarStore()
        if settings.tunnel_autostart:
            _start_tunnel(app)
        if settings.scheduler_enabled:
            bg.append(asyncio.create_task(_scheduler(app)))
            bg.append(asyncio.create_task(_watchdog(app)))
        yield
        for t in bg:
            t.cancel()
        app.state.controller.adapter.stop()
        if settings.tunnel_autostart:
            from app import tunnel as _tunnel

            if _tunnel.ACTIVE is not None:
                _tunnel.ACTIVE.stop()
                _tunnel.ACTIVE = None
        await app.state.http.aclose()
        engine.dispose()

    app = FastAPI(title="Paytience", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.settings = settings
    app.state.mode = settings.mode  # "full" (local engine) | "client" (decisions from owner server); design 2026-12-07
    app.state.live_flag = {"ok": False}  # D186: True only while the Live-Readiness Checklist passes
    from app.execution.adapters.ankhreflect import AnkhLink

    app.state.ankh_link = AnkhLink()  # D194: the one AnkhReflect add-on connection (docs/ANKHREFLECT_SPEC.md)
    app.state.clock = clock or SystemClock()
    app.state.rules = RulesHolder(rules, plan=settings.rules_path.stem)
    app.state.engine = engine
    app.state.sessionmaker = make_sessionmaker(engine)
    app.state.hub = Hub()
    app.state.bus = EventBus(app.state.hub, app.state.sessionmaker, app.state.clock.now)
    _wire_discord(app, settings)
    app.state.login_limiter = RateLimiter(5, 60)
    app.state.webhook_limiter = SlidingWindow(rules.rules.webhook.rate_limit_per_min, 60)
    app.state.webhook_stats = WebhookStats()
    app.state.market = MarketStateStore()
    app.state.ws_throttle = {}
    app.state.signal_locks = {}
    app.state.inflight_events = set()  # event ids whose background processing is running (replay skips them)
    app.state.replay_attempts = {}
    app.state.calendar = no_calendar
    app.state.stats_cache = StatsCache()
    sim = SimAdapter(
        app.state.clock,
        {k: SimInstrument(v.tick, v.tick_value, v.fee_rt) for k, v in rules.rules.instruments.items()},
        rules.rules.trade_plan.slippage_ticks,
    )
    broker = RoutingAdapter(sim)
    app.state.controller = Controller(
        app.state.sessionmaker,
        app.state.clock,
        app.state.rules,
        broker,
        OrderManager(
            broker,
            rules.rules.drawdown_guard.runner_trail_r,
            rules.rules.behavior.min_hold_seconds,
            rules.rules.drawdown_guard.early_exits_until_r,
            holder=app.state.rules,  # B3: hold / trail / early-exit rules read live (Risk-page edits apply at once)
        ),
    )
    app.state.controller.bus = app.state.bus
    app.state.ta = TradingAgentsAdapter(
        settings.ta_python, rules.rules.bias.pinned_version, timeout_s=rules.rules.bias.timeout_min * 60
    )

    @app.middleware("http")
    async def headers(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        resp = await call_next(request)
        for k, v in SECURITY_HEADERS.items():
            resp.headers.setdefault(k, v)
        return resp

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception) -> JSONResponse:  # §1.9: never silent
        log.error("unhandled", path=request.url.path, error=type(exc).__name__, detail=str(exc)[:300], exc_info=True)
        return JSONResponse({"detail": "internal error — see logs"}, status_code=500)

    app.include_router(router)
    app.include_router(webhook_router)
    app.include_router(signals_router)
    app.include_router(logs_router)
    app.include_router(risk_router)
    app.include_router(automation_router)
    app.include_router(live_router)
    app.include_router(dashboard_router)
    app.include_router(ai_ledger_router)
    app.include_router(research_router)  # D94: information only
    app.include_router(income_router)
    app.include_router(plan_router)  # before payouts: /payouts/settings must not hit /payouts/{pid}
    app.include_router(payouts_router)
    app.include_router(journal_router)
    app.include_router(orders_router)
    app.include_router(notifications_router)
    app.include_router(insights_router)
    app.include_router(backtest_router)
    app.include_router(gate_router)
    app.include_router(lab_router)
    app.include_router(market_router)
    app.include_router(replay_router)
    app.include_router(orderflow_router)  # D98: order-flow chart (display only, estimated)
    app.include_router(strategy_gates_router)  # D106: per-strategy gates (read-only)
    app.include_router(updates_router)
    app.include_router(system_router)  # D97: local-only shutdown for a newer start
    app.include_router(ankh_setup_router)  # D238: one-tap add-on install (developer-only)
    app.include_router(dev_router)  # D195: developer lock for the AnkhReflect option
    app.include_router(beast_clients_router)  # client mode: Clients page inside this app, developer mode only
    app.add_middleware(DevTokenMiddleware)  # D201: dev mode per tab + per run (token in memory only)

    @app.websocket("/api/ws")
    @app.websocket("/ws")
    async def ws_endpoint(ws: WebSocket) -> None:
        with app.state.sessionmaker() as s:
            ok = resolve_session(s, ws.cookies.get(SESSION_COOKIE), app.state.clock) is not None
        if not ok:
            await ws.close(code=4401)
            return
        await ws.accept()
        await app.state.hub.add(ws)
        try:
            while True:
                msg = await ws.receive_text()  # pings from client keep the socket alive
                if msg == "ping":  # D235: answer so the client can tell a half-open socket within ~15 s
                    await ws.send_text("pong")
        except WebSocketDisconnect:
            pass
        finally:
            await app.state.hub.remove(ws)

    @app.websocket("/api/ankh/ws")
    async def ankh_ws(ws: WebSocket) -> None:
        """D194 AnkhReflect relay: the NinjaTrader add-on connects OUT to here. First frame = hello with the pairing
        secret (constant-time compare). One add-on at a time. Secrets are never logged."""
        await ankh_session(app, ws)

    dist = settings.web_dist
    if dist.exists():
        app.mount("/assets", _ImmutableAssets(directory=dist / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        async def spa(path: str) -> Response:
            if path.startswith("api/"):
                return JSONResponse({"detail": "Not Found"}, status_code=404)
            f = (dist / path).resolve()
            if path and f.is_file() and dist.resolve() in f.parents:
                return FileResponse(f, headers=NO_CACHE)  # sw.js, manifest, icons: always revalidate
            return FileResponse(dist / "index.html", headers=NO_STORE)  # D97: never serve a cached old interface

    return app


NO_STORE = {"Cache-Control": "no-store"}  # D97: index.html + SPA fallback
NO_CACHE = {"Cache-Control": "no-cache"}


class _ImmutableAssets(StaticFiles):
    """Vite's /assets/* names contain a content hash, so they can be cached forever; index.html never is."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        resp = await super().get_response(path, scope)
        if resp.status_code == 200:
            resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return resp


def _decimal_guard() -> None:
    assert Decimal("0.1") + Decimal("0.2") == Decimal("0.3")


_decimal_guard()
