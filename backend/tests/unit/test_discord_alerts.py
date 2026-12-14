from datetime import UTC, datetime, timedelta
from datetime import time as dtime

from app.discord_alerts import AnkhGapMonitor, DiscordAlerter

URL = "https://discord.com/api/webhooks/1/x"


class FakeHTTP:
    def __init__(self, fail=False):
        self.calls, self.fail = [], fail

    def __call__(self, url, payload, timeout):
        self.calls.append((url, payload, timeout))
        if self.fail:
            raise OSError("down")


def make(url=URL, **k):
    http = FakeHTTP(k.pop("fail", False))
    t = [0.0]
    a = DiscordAlerter(lambda: url, transport=http, background=False, monotonic=lambda: t[0], **k)
    return a, http, t


def test_off_without_url():
    a, http, _ = make(url=None)
    a.forward("error", "boom")
    assert http.calls == []


def test_bad_url_never_sent():
    a, http, _ = make(url="https://evil.example/hook")
    a.forward("error", "boom")
    assert http.calls == []


def test_error_and_alert_kinds_forwarded_info_not():
    a, http, _ = make()
    assert a.forward("error", "e1")
    assert a.forward("warn", "Account resumed", "", "pause")
    assert not a.forward("info", "hello")
    assert len(http.calls) == 2 and "e1" in http.calls[0][1]["content"]


def test_rate_limit_per_title():
    a, http, t = make(cooldown_s=600)
    a.forward("error", "same")
    t[0] = 100
    assert not a.forward("error", "same")
    t[0] = 700
    assert a.forward("error", "same")
    assert len(http.calls) == 2


def test_send_failure_never_raises():
    a, _http, _ = make(fail=True)
    assert a.forward("error", "x") is True


def test_ankh_gap_alert_once_in_window_and_reconnect():
    sent = []
    m = AnkhGapMonitor(lambda *a: sent.append(a), after_s=60, window_start=dtime(6), window_end=dtime(17))
    t0 = datetime(2026, 12, 14, 15, 0, tzinfo=UTC)  # Monday 10:00 New York
    assert not m.check(t0, False)
    assert not m.check(t0 + timedelta(seconds=60), False)
    assert m.check(t0 + timedelta(seconds=61), False)
    assert not m.check(t0 + timedelta(seconds=300), False)  # once per outage
    m.check(t0 + timedelta(seconds=400), True)
    assert [s[1] for s in sent] == ["AnkhReflect add-on not connected", "AnkhReflect add-on reconnected"]


def test_ankh_gap_silent_outside_window_and_weekend():
    sent = []
    m = AnkhGapMonitor(lambda *a: sent.append(a))
    night = datetime(2026, 12, 14, 23, 0, tzinfo=UTC)  # 18:00 NY
    sat = datetime(2026, 12, 12, 15, 0, tzinfo=UTC)
    for base in (night, sat):
        m.check(base, False)
        m.check(base + timedelta(seconds=120), False)
    assert sent == []
