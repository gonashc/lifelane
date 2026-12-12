"""Limits for a copy of Lifelane that is open to the internet. Switched on by LIFELANE_PUBLIC=1.

- Anyone can use the resident page. Saved results are free and unlimited.
- Live searches cost money, so all visitors together share a fixed number per hour.
- Every other page needs LIFELANE_PASSWORD (any user name). With no password set, they stay closed.
"""

import base64
import os
import secrets
import time
from collections import deque
from datetime import datetime, timezone

from fastapi import Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, PlainTextResponse

from lifelane.core.service import FRESH_FOR
from lifelane.core.store import list_supplies

SEARCHES_PER_HOUR = 20
_searches: deque[float] = deque()


def _password_ok(request: Request) -> bool:
    expected = os.getenv("LIFELANE_PASSWORD", "")
    scheme, _, value = request.headers.get("authorization", "").partition(" ")
    if not expected or scheme.lower() != "basic":
        return False
    try:
        given = base64.b64decode(value).partition(b":")[2]
    except ValueError:
        return False
    return secrets.compare_digest(given, expected.encode())


def _is_saved(request: Request) -> bool:
    """True when find_supplies will answer from saved results, without a live search."""
    q = request.query_params
    if q.get("refresh", "false").lower() not in ("false", "0", "no", "off", "f", "n"):
        return False
    if q.get("need") not in ("food", "medicine") or not q.get("city"):
        return False
    saved = list_supplies(q["city"], q["need"])
    newest = max((datetime.fromisoformat(s.checked_at) for s in saved), default=None)
    return newest is not None and datetime.now(timezone.utc) - newest < FRESH_FOR


def _take_search() -> bool:
    now = time.monotonic()
    while _searches and now - _searches[0] > 3600:
        _searches.popleft()
    if len(_searches) >= SEARCHES_PER_HOUR:
        return False
    _searches.append(now)
    return True


async def guard(request: Request, call_next):
    if os.getenv("LIFELANE_PUBLIC") != "1":
        return await call_next(request)
    path = request.url.path.rstrip("/")
    if path in ("", "/residents", "/residents/api/saved"):
        return await call_next(request)
    if path == "/residents/api/supplies":
        if await run_in_threadpool(_is_saved, request) or _take_search():
            return await call_next(request)
        return JSONResponse({"detail": "Search limit reached. Try again later."}, status_code=429)
    if _password_ok(request):
        return await call_next(request)
    if not os.getenv("LIFELANE_PASSWORD"):
        return PlainTextResponse("This page is for the Lifelane team only.", status_code=403)
    return PlainTextResponse("Password needed.", status_code=401, headers={"WWW-Authenticate": 'Basic realm="Lifelane"'})
