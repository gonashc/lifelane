"""find_supplies() is the one function both sides call."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from . import extract, search, store, tracing
from .models import Need, SupplyResult

log = logging.getLogger(__name__)
FRESH_FOR = timedelta(minutes=30)


def find_supplies(city: str, need: Need, refresh: bool = False) -> SupplyResult:
    """Saved results if checked in the last 30 minutes, otherwise a live search."""
    need = Need(need)
    with tracing.trace("find_supplies", city=city, need=need.value) as info:
        result = _find(city, need, refresh, info)
        info["returned"] = len(result.supplies)
        return result


def _find(city: str, need: Need, refresh: bool, info: dict) -> SupplyResult:
    saved = store.list_supplies(city, need)
    newest = max((datetime.fromisoformat(s.checked_at) for s in saved), default=None)
    if not refresh and newest and datetime.now(timezone.utc) - newest < FRESH_FOR:
        info["from_saved"] = True
        return SupplyResult(city=city, need=need, supplies=saved, from_saved=True)

    try:
        found = extract.extract(city, need, search.search(city, need))
    except Exception as exc:
        log.exception("Live search failed")
        info["error"] = type(exc).__name__
        hint = "Showing saved results, which may be out of date." if saved else "Try again in a minute, or call 211."
        return SupplyResult(city=city, need=need, supplies=saved, from_saved=True, message=f"Live search isn't working right now. {hint}")

    if not found:
        return SupplyResult(
            city=city, need=need, supplies=saved, from_saved=bool(saved),
            message="We found no new results we could back up with a source. Call 211 for local help.",
        )
    store.save_supplies(city, need, found)
    return SupplyResult(city=city, need=need, supplies=store.list_supplies(city, need))
