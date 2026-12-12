"""Saved supplies and coordinator updates, in one SQLite file (lifelane.db)."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from .models import Need, Status, Supply


@contextmanager
def _db():
    con = sqlite3.connect(os.getenv("LIFELANE_DB", "lifelane.db"), timeout=10)
    try:
        con.execute(
            "CREATE TABLE IF NOT EXISTS supplies (id TEXT PRIMARY KEY, city_key TEXT NOT NULL, "
            "need TEXT NOT NULL, status TEXT NOT NULL, position INTEGER NOT NULL, data TEXT NOT NULL)"
        )
        with con:
            yield con
    finally:
        con.close()


def _key(city: str) -> str:
    return " ".join(city.lower().replace(",", " ").split())


def list_supplies(city: str | None = None, need: Need | None = None) -> list[Supply]:
    """Everything saved, optionally for one city and/or need. Costs nothing to call."""
    sql, args = "SELECT data FROM supplies WHERE 1=1", []
    if city:
        sql, args = sql + " AND city_key = ?", args + [_key(city)]
    if need:
        sql, args = sql + " AND need = ?", args + [Need(need).value]
    with _db() as con:
        return [Supply.model_validate_json(row[0]) for row in con.execute(sql + " ORDER BY position", args)]


def save_supplies(city: str, need: Need, supplies: list[Supply]) -> None:
    """Replace the unverified web results. Coordinator updates always survive a new search."""
    with _db() as con:
        con.execute(
            "DELETE FROM supplies WHERE city_key = ? AND need = ? AND status = ?",
            (_key(city), need.value, Status.unverified.value),
        )
        for i, s in enumerate(supplies):
            con.execute(
                "INSERT OR IGNORE INTO supplies VALUES (?, ?, ?, ?, ?, ?)",
                (s.id, _key(city), need.value, s.status.value, i, s.model_dump_json()),
            )


def set_status(supply_id: str, status: Status, note: str = "") -> Supply | None:
    """Coordinators call this. Returns the updated supply, or None if the id is unknown."""
    with _db() as con:
        row = con.execute("SELECT data FROM supplies WHERE id = ?", (supply_id,)).fetchone()
        if row is None:
            return None
        supply = Supply.model_validate_json(row[0])
        supply.status = Status(status)
        supply.status_note = note.strip()[:200]
        supply.status_updated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        con.execute("UPDATE supplies SET status = ?, data = ? WHERE id = ?", (supply.status.value, supply.model_dump_json(), supply_id))
        return supply
