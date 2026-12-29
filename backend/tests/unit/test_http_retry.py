import httpx
import pytest

from app.api.routes import http_client
from app.http_retry import get_with_retry


async def test_get_retries_connect_errors_then_succeeds():
    n = {"i": 0}

    def h(req):
        n["i"] += 1
        if n["i"] < 3:
            raise httpx.ConnectError("x")
        return httpx.Response(200, text="ok")

    c = httpx.AsyncClient(transport=httpx.MockTransport(h))
    assert (await get_with_retry(c, "http://x/", base_s=0.001)).text == "ok" and n["i"] == 3


async def test_get_gives_up_after_retries_and_ignores_http_status():
    n = {"i": 0}

    def h(req):
        n["i"] += 1
        raise httpx.ConnectTimeout("x")

    c = httpx.AsyncClient(transport=httpx.MockTransport(h))
    with pytest.raises(httpx.ConnectTimeout):
        await get_with_retry(c, "http://x/", retries=2, base_s=0.001)
    assert n["i"] == 3
    c2 = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    assert (await get_with_retry(c2, "http://x/")).status_code == 500  # a reply is never retried


async def test_shared_client_timeouts_and_pool():
    c = http_client(10.0)
    assert c.timeout.connect == 5.0 and c.timeout.read == 10.0
    await c.aclose()
