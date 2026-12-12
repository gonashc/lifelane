"""Records each step of a search (Tavily, Claude, source checks) so it can be seen at /traces.

Never record API keys, prompts or page text here. A tracing problem must never break a search.
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import time
import uuid
from contextlib import closing, contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone

log = logging.getLogger(__name__)
KEEP = 200
_current: ContextVar[dict | None] = ContextVar("lifelane_trace", default=None)


def _db() -> sqlite3.Connection:
    con = sqlite3.connect(os.getenv("LIFELANE_DB", "lifelane.db"), timeout=5)
    con.execute("CREATE TABLE IF NOT EXISTS traces (n INTEGER PRIMARY KEY AUTOINCREMENT, data TEXT NOT NULL)")
    return con


def _save(trace: dict) -> None:
    try:
        with closing(_db()) as con, con:
            con.execute("INSERT INTO traces (data) VALUES (?)", (json.dumps({k: v for k, v in trace.items() if k != "_t0"}),))
            con.execute("DELETE FROM traces WHERE n <= (SELECT MAX(n) FROM traces) - ?", (KEEP,))
    except Exception as exc:
        log.warning("Could not save trace: %s", type(exc).__name__)


@contextmanager
def trace(name: str, **info):
    """One whole request. Yields a dict; anything added to it is recorded."""
    record = {"id": uuid.uuid4().hex[:8], "name": name, "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "ok": True, "info": info, "spans": [], "_t0": time.perf_counter()}
    token = _current.set(record)
    try:
        yield record["info"]
    except Exception as exc:
        record["ok"], record["info"]["error"] = False, type(exc).__name__
        raise
    finally:
        _current.reset(token)
        record["ms"] = round((time.perf_counter() - record["_t0"]) * 1000)
        record["ok"] = record["ok"] and "error" not in record["info"]
        _save(record)


@contextmanager
def span(name: str, service: str, **info):
    """One step inside a trace. Errors are recorded by type only, then raised as usual."""
    parent, start, ok = _current.get(), time.perf_counter(), True
    try:
        yield info
    except Exception as exc:
        ok, info["error"] = False, type(exc).__name__
        raise
    finally:
        if parent is not None:
            parent["spans"].append({"name": name, "service": service, "ok": ok, "info": info,
                                    "start_ms": round((start - parent["_t0"]) * 1000),
                                    "ms": round((time.perf_counter() - start) * 1000)})


def recent(limit: int = 50) -> list[dict]:
    """Newest first."""
    with closing(_db()) as con:
        return [json.loads(r[0]) for r in con.execute("SELECT data FROM traces ORDER BY n DESC LIMIT ?", (limit,))]
