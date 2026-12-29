"""Retry helper for IDEMPOTENT GET calls only (D235). Never use for order placement / cancel / modify."""

from __future__ import annotations

import asyncio
import random
from typing import Any

import httpx

RETRYABLE = (httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout, httpx.RemoteProtocolError)


async def get_with_retry(
    http: httpx.AsyncClient, url: str, *, retries: int = 2, base_s: float = 0.25, **kw: Any
) -> httpx.Response:
    """GET with up to `retries` extra attempts on transient network errors, jittered exponential backoff."""
    attempt = 0
    while True:
        try:
            return await http.get(url, **kw)
        except RETRYABLE:
            if attempt >= retries:
                raise
            await asyncio.sleep(base_s * 2**attempt * (0.5 + random.random()))  # noqa: S311 - jitter, not security
            attempt += 1
