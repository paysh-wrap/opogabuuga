"""D249: the header badge counts only connections in use; alternatives of a working route are not 'missing'."""

from app.api.routes import _counted


def v(i: str, status: str, required: bool = False) -> dict:
    return {"id": i, "name": i.upper(), "status": status, "required": required}


def test_counted_skips_unused_optional_and_covered_alternatives():
    views = [
        v("tradingview", "connected", True),
        v("ankhreflect", "connected"),
        v("crosstrade", "failed"),  # alternative of a working route
        v("tradovate", "not_set"),
        v("ngrok", "connected"),
        v("tunnel", "not_set"),
        v("discord", "not_set"),  # optional, never set up
        v("lucid", "failed"),  # set up and broken: still counted
        v("calendar", "link"),
        v("databento", "not_set", True),  # required: always counted
    ]
    assert [x["id"] for x in _counted(views)] == ["tradingview", "ankhreflect", "ngrok", "lucid", "databento"]


def test_without_a_working_route_both_alternatives_count():
    views = [v("ankhreflect", "failed"), v("crosstrade", "failed")]
    assert [x["id"] for x in _counted(views)] == ["ankhreflect", "crosstrade"]
