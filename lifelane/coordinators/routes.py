"""Coordinator side (Shyam).

Coordinators review what the web search found, then confirm each place: open, closed
or out of stock. Only these routes change a status; residents see the update on their next poll.

    GET  /coordinators                          the coordinator page
    GET  /coordinators/api/supplies             saved supplies (filter by city, need, status)
    GET  /coordinators/api/summary?city=...     counts by need and status, plus gaps
    POST /coordinators/api/supplies/{id}/status set a status and a note
    POST /coordinators/api/search               run a fresh web search (new results start unverified)
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from lifelane.core.models import Need, Status, Supply, SupplyResult
from lifelane.core.service import find_supplies
from lifelane.core.store import list_supplies, set_status

router = APIRouter()
CITY_PATTERN = r"^[^\W\d_][\w .,'\-]*$"  # same rule as the resident side
City = Annotated[str, Query(min_length=2, max_length=80, pattern=CITY_PATTERN)]
PAGE = Path(__file__).with_name("page.html")


class StatusUpdate(BaseModel):
    status: Status
    note: str = Field(default="", max_length=200)


class SearchRequest(BaseModel):
    city: str = Field(min_length=2, max_length=80, pattern=CITY_PATTERN)
    need: Need


@router.get("", response_class=HTMLResponse, include_in_schema=False)
def page() -> str:
    return PAGE.read_text(encoding="utf-8")


@router.get("/api/supplies")
def supplies(city: City | None = None, need: Need | None = None, status: Status | None = None) -> list[Supply]:
    found = list_supplies(city, need)
    return [s for s in found if status is None or s.status is status]


@router.get("/api/summary")
def summary(city: City) -> dict:
    """How many places per need are in each status, and which needs have nothing confirmed open."""
    counts = {n.value: {s.value: 0 for s in Status} for n in Need}
    for s in list_supplies(city):
        counts[s.need.value][s.status.value] += 1
    gaps = [n for n, c in counts.items() if c[Status.open.value] == 0]
    to_review = sum(c[Status.unverified.value] for c in counts.values())
    return {"city": city, "counts": counts, "gaps": gaps, "to_review": to_review}


@router.post("/api/supplies/{supply_id}/status")
def update_status(supply_id: str, update: StatusUpdate) -> Supply:
    supply = set_status(supply_id, update.status, update.note)
    if supply is None:
        raise HTTPException(status_code=404, detail="No saved supply with that id")
    return supply


@router.post("/api/search")
def search(req: SearchRequest) -> SupplyResult:
    """Live Tavily + Claude search. Takes up to a minute and uses credits; confirmed statuses are kept."""
    return find_supplies(req.city, req.need, refresh=True)
