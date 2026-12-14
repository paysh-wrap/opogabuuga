"""Discord alerts (opus_overseer §3 "Watchdog / auto-restart", §5 item 10).

OFF until the owner saves a Discord webhook URL on the Connections page (provider "discord", stored encrypted
like every other credential). Never hard-codes a URL and never logs it. Sending is fire-and-forget on a daemon
thread with a short timeout: a slow or failing Discord can never block or break the trading path (§1.8: failures
are logged). Rate-limited per title so one outage cannot spam the channel.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, time as dtime
from typing import Any
from zoneinfo import ZoneInfo

import structlog

log = structlog.get_logger()

WEBHOOK_PREFIXES = ("https://discord.com/api/webhooks/", "https://discordapp.com/api/webhooks/")
ALERT_KINDS = frozenset({"restart", "broker", "kill_switch", "pause", "ankh_gap"})  # forwarded at any level
Transport = Callable[[str, dict[str, Any], float], None]  # (url, json, timeout_s) -> raises on failure


def httpx_transport(url: str, payload: dict[str, Any], timeout_s: float) -> None:
    import httpx

    r = httpx.post(url, json=payload, timeout=timeout_s)
    r.raise_for_status()


@dataclass
class DiscordAlerter:
    webhook_url: Callable[[], str | None]  # read lazily (owner may add/remove it at any time)
    transport: Transport = httpx_transport
    timeout_s: float = 5.0
    cooldown_s: float = 600.0  # same title at most once per cooldown
    monotonic: Callable[[], float] = time.monotonic
    background: bool = True  # tests run inline
    _last: dict[str, float] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def should_forward(self, level: str, kind: str) -> bool:
        return level == "error" or kind in ALERT_KINDS

    def forward(self, level: str, title: str, body: str = "", kind: str = "general") -> bool:
        """Notify-hub hook. Returns True when a send was queued. Never raises."""
        try:
            if not self.should_forward(level, kind):
                return False
            now = self.monotonic()
            with self._lock:
                last = self._last.get(title)
                if last is not None and now - last < self.cooldown_s:
                    return False
                self._last[title] = now
            text = f"**Paytience {level.upper()}**: {title}" + (f"\n{body[:1500]}" if body else "")
            if self.background:
                threading.Thread(target=self._send, args=(text,), name="discord-alert", daemon=True).start()
            else:
                self._send(text)
            return True
        except Exception as e:  # noqa: BLE001 - never into the caller
            log.error("discord.forward_failed", error=type(e).__name__)
            return False

    def _send(self, text: str) -> None:
        try:
            url = self.webhook_url()
        except Exception as e:  # noqa: BLE001
            log.error("discord.url_read_failed", error=type(e).__name__)
            return
        if not url:
            return  # OFF until the owner sets a webhook URL
        if not url.startswith(WEBHOOK_PREFIXES):
            log.error("discord.bad_webhook_url")  # never log the URL itself
            return
        try:
            self.transport(url, {"content": text[:1900]}, self.timeout_s)
        except Exception as e:  # noqa: BLE001 - logged, never raised (§1.8)
            log.error("discord.send_failed", error=type(e).__name__)


@dataclass
class AnkhGapMonitor:
    """Alert once per outage when the AnkhReflect add-on is not connected for more than `after_s` inside the
    weekday window (config, America/New_York by default). Pure: the caller passes now + connected."""

    notify: Callable[[str, str, str, str], None]
    after_s: float = 60.0
    window_start: dtime = dtime(6, 0)
    window_end: dtime = dtime(17, 0)
    tz: str = "America/New_York"
    _down_since: datetime | None = None
    _alerted: bool = False

    def in_window(self, now: datetime) -> bool:
        local = now.astimezone(ZoneInfo(self.tz))
        return local.weekday() < 5 and self.window_start <= local.time() < self.window_end

    def check(self, now: datetime, connected: bool) -> bool:
        if connected:
            if self._alerted:
                self.notify("info", "AnkhReflect add-on reconnected", "", "ankh_gap")
            self._down_since, self._alerted = None, False
            return False
        if not self.in_window(now):
            self._down_since = None  # outside hours: the clock restarts at window open
            return False
        if self._down_since is None:
            self._down_since = now
        gap = (now - self._down_since).total_seconds()
        if gap > self.after_s and not self._alerted:
            self._alerted = True
            self.notify(
                "error",
                "AnkhReflect add-on not connected",
                f"Not connected for {int(gap)} s. New live entries are refused until it reconnects.",
                "ankh_gap",
            )
            return True
        return False


def parse_hhmm(s: str) -> dtime:
    h, m = s.split(":")
    return dtime(int(h), int(m))
