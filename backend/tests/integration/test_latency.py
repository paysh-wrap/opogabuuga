"""D235 latency instrumentation: windows, API payload (auth), webhook ack-before-processing, synthetic ack benchmark."""

import threading
import time

from app.monitor import latency
from app.monitor.latency import LatencyBoard
from tests.integration.test_webhook import hb


def test_window_percentiles_and_cap():
    b = LatencyBoard(window=300)
    for i in range(1, 401):
        b.record("m", float(i))
    b.record("m", float("nan"))
    b.record("m", -1.0)
    s = b.snapshot()["m"]
    assert s["count"] == 300 and s["last"] == 400.0 and s["max"] == 400.0
    assert 249 <= s["p50"] <= 251 and 380 <= s["p95"] <= 391  # window = 101..400
    assert b.snapshot().get("none") is None


def test_thread_safe_and_timer():
    b = LatencyBoard()
    ts = [threading.Thread(target=lambda: [b.record("t", 1.0) for _ in range(200)]) for _ in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert b.snapshot()["t"]["count"] == 300
    with b.timer("sleep"):
        time.sleep(0.02)
    assert b.snapshot()["sleep"]["last"] >= 15


def test_endpoint_requires_login(client):
    assert client.get("/api/monitor/latency").status_code == 401


def test_webhook_records_and_acks_before_processing(authed):
    latency.BOARD._m.clear()
    r = authed.post("/api/webhook/tradingview", json=hb())
    assert r.status_code == 200
    m = authed.get("/api/monitor/latency").json()
    assert m["warn_ms"] == 1000
    assert m["metrics"]["webhook_ack_ms"]["count"] == 1
    assert m["metrics"]["webhook_db_ms"]["count"] == 1
    assert m["metrics"]["webhook_process_ms"]["count"] == 1  # background task ran after the response
    assert m["metrics"]["bar_lag_ms"]["count"] == 1
    for k in ("webhook_lock_wait_ms", "webhook_strategy_ms", "webhook_after_ms"):  # D249: processing split up
        assert m["metrics"][k]["count"] == 1, k


def test_synthetic_ack_benchmark(authed, capsys):
    """No network: 25 distinct heartbeats through the real receive path; the ack stays far below TradingView's limit."""
    latency.BOARD._m.clear()
    for i in range(25):
        assert authed.post("/api/webhook/tradingview", json=hb(age_s=1 + i)).status_code == 200
    s = latency.BOARD.snapshot()["webhook_ack_ms"]
    with capsys.disabled():
        print(f"\nSYNTH webhook_ack_ms n={s['count']} p50={s['p50']} p95={s['p95']} max={s['max']}")
    assert s["count"] == 25 and s["p95"] < 1000


def test_ws_answers_ping_with_pong(authed):
    with authed.websocket_connect("/api/ws") as ws:
        ws.send_text("ping")
        assert ws.receive_text() == "pong"
