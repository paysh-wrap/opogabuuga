"""TradingView webhook payload (§5.4). Prices are Decimal; times are epoch ms of the bar CLOSE."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator

EventName = Literal[
    "HEARTBEAT",
    "C1_SWEPT",
    "CISD",
    "MODEL_CONFIRMED",
    "T1_HIT",
    "T2_HIT",
    "MODEL_FAILED",
    "C3_CLOSED",
    "MSO_CHOCH",
    "MSO_BOS",
    "MSO_DIV",
    "ORDER_FLOW",
    "FOOTPRINT",  # D253 real per-price volume of one 5m bar (Order Flow page only, never a signal)
]
FRACTAL_EVENTS = {"C1_SWEPT", "CISD", "MODEL_CONFIRMED", "T1_HIT", "T2_HIT", "MODEL_FAILED", "C3_CLOSED"}
MSO_EVENTS = {"MSO_CHOCH", "MSO_BOS", "MSO_DIV"}


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Ohlcv(_M):
    o: Decimal
    h: Decimal
    l: Decimal  # noqa: E741
    c: Decimal
    v: Decimal = Decimal(0)
    up_volume: Decimal | None = None  # D112 optional real split (absent → unknown)
    down_volume: Decimal | None = None
    delta: Decimal | None = None


class FractalFields(_M):
    c1_high: Decimal
    c1_low: Decimal
    c1_time_ms: int
    htf_atr14: Decimal | None = None
    t1: Decimal
    t2: Decimal
    invalid: Decimal
    sweep_extreme: Decimal
    sweep_time_ms: int
    cisd_level: Decimal | None = None
    cisd_before_c2_close: bool = False
    t1_preticked: bool = False
    c3_close_time_ms: int | None = None


class MsoFields(_M):
    trend: Literal["BULL", "BEAR", "NONE"]
    osc: Decimal | None = Field(default=None, ge=0, le=100)
    div: Literal["BULL", "BEAR"] | None = None
    htf_trend: Literal["BULL", "BEAR", "NONE"] | None = None
    confirm_time_ms: int


class OrderFlowFields(_M):
    """D95: one order-flow signal from pine/Paytience_OrderFlow.pine. stop/target are informational — the engine
    rebuilds them (engine/order_flow.py)."""

    kind: Literal["ABSORPTION", "DELTA_DIVERGENCE", "STACKED_IMBALANCE", "SWEEP", "POC_MAGNET"]
    entry: Decimal = Field(gt=0)
    defended: Decimal = Field(gt=0)
    stop: Decimal | None = None
    target: Decimal | None = None
    delta: Decimal | None = None
    cum_delta: Decimal | None = None
    poc: Decimal | None = None
    # D101 AR Model layers (optional: older indicator versions omit them → the engine skips OF_NO_CONFIRM)
    env: Literal["EXPANSION", "ROTATION", "COMPRESSION"] | None = None
    location_zone: str | None = Field(default=None, max_length=24)  # label only (F0705 … / BEYOND_0886)
    fib: Decimal | None = Field(default=None, ge=0, le=5)
    value_side: Literal["BELOW_VAL", "IN_VALUE", "ABOVE_VAH"] | None = None
    path_zone: Literal["INSIDE", "L1", "AVR-", "AVR", "AVR+", "MAX"] | None = None
    path_side: Literal["ABOVE", "BELOW", "INSIDE"] | None = None
    delta_source: Literal["real", "est"] | None = None
    confirm_time: int | None = Field(default=None, gt=1_500_000_000_000, lt=4_000_000_000_000)
    absorption_low: Decimal | None = Field(default=None, gt=0)
    absorption_high: Decimal | None = Field(default=None, gt=0)
    stacked: int | None = Field(default=None, ge=0, le=100)
    # D108 Casper refinements (optional; an active rule without its field skips OF_CASPER_<RULE>)
    close_pos: Decimal | None = Field(default=None, ge=0, le=1)
    cvd_slope: Decimal | None = None
    open_vs_value: Literal["BELOW_VAL", "IN_VALUE", "ABOVE_VAH"] | None = None
    prior_va_width_atr: Decimal | None = Field(default=None, ge=0, le=100)
    # D247 key levels (the level the confirmation candle formed at) + reference levels
    prev_rth_vah: Decimal | None = Field(default=None, gt=0)
    prev_rth_val: Decimal | None = Field(default=None, gt=0)
    prev_rth_poc: Decimal | None = Field(default=None, gt=0)
    eth_vwap: Decimal | None = Field(default=None, gt=0)
    key_level_type: (
        Literal["ETH_VWAP", "PRIOR_VAH", "PRIOR_VAL", "PRIOR_POC", "PRIOR_HIGH", "PRIOR_LOW", "OVN_HIGH", "OVN_LOW",
                "WEEK_HIGH", "WEEK_LOW", "LVN", "DELTA_OUTLIER"]
        | None
    ) = None  # fmt: skip
    # D253 closed 1h / 4h market structure (higher high + higher low = BULL); absent = older indicator
    htf_1h: Literal["BULL", "BEAR", "NONE"] | None = None
    htf_4h: Literal["BULL", "BEAR", "NONE"] | None = None


class FootprintFields(_M):
    """D253: real TradingView footprint (request.footprint) of one 5m bar. buy[i] / sell[i] = contracts traded at the
    ask / bid in the row whose low edge is lo + i × row. closed = False while the bar is still forming."""

    open_ms: int = Field(gt=1_500_000_000_000, lt=4_000_000_000_000)
    closed: bool
    row: Decimal = Field(gt=0)
    lo: Decimal = Field(gt=0)
    buy: list[int] = Field(min_length=1, max_length=200)
    sell: list[int] = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def _check(self) -> FootprintFields:
        if len(self.buy) != len(self.sell):
            raise ValueError("buy and sell need the same number of rows")
        if any(x < 0 for x in (*self.buy, *self.sell)):
            raise ValueError("volume must be >= 0")
        return self


class WebhookPayload(_M):
    v: Literal[1]
    secret: SecretStr
    id: str = Field(min_length=1, max_length=160)
    symbol: str = Field(min_length=1, max_length=32)
    profile: Literal["TIGHT", "STD"]
    tf: str = Field(min_length=1, max_length=8)
    bar_time_ms: int = Field(gt=1_500_000_000_000, lt=4_000_000_000_000)
    event: EventName
    direction: Literal["LONG", "SHORT", "NONE"]
    price: Ohlcv | None = None
    data_feed: Literal["realtime", "delayed", "unknown"] | None = None  # D112 Pine timenow vs time_close
    fractal: FractalFields | None = None
    mso: MsoFields | None = None
    order_flow: OrderFlowFields | None = None
    footprint: FootprintFields | None = None
