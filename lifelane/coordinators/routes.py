"""Coordinator side (Shyam).

Coordinators confirm web results by phone or in person, then mark each place open,
out of stock or closed. Only these routes change a status; the resident page polls
/residents/api/saved and shows the update within about 4 seconds.

    GET  /coordinators                          the coordinator page
    GET  /coordinators/api/supplies             saved supplies for a city and need
    POST /coordinators/api/search               find_supplies (saved if recent, else live)
    POST /coordinators/api/supplies/{id}/status set a status and a note
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from lifelane.core.models import Need, Status, Supply, SupplyResult
from lifelane.core.service import find_supplies
from lifelane.core.store import list_supplies, set_status

router = APIRouter()
CITY_PATTERN = r"^[^\W\d_][\w .,'\-]*$"  # same rule as the resident routes
City = Annotated[str, Query(min_length=2, max_length=80, pattern=CITY_PATTERN)]


class SearchRequest(BaseModel):
    city: str = Field(min_length=2, max_length=80, pattern=CITY_PATTERN)
    need: Need


class StatusUpdate(BaseModel):
    status: Status
    note: str = Field(default="", max_length=200)


@router.get("", include_in_schema=False)
def page() -> FileResponse:
    return FileResponse(Path(__file__).with_name("page.html"))


@router.get("/api/supplies")
def supplies(city: City, need: Need) -> list[Supply]:
    return list_supplies(city, need)


@router.post("/api/search")
def search(req: SearchRequest) -> SupplyResult:
    """Saved results if checked in the last 30 minutes, otherwise a live search (about 15 seconds)."""
    return find_supplies(req.city, req.need)


@router.post("/api/supplies/{supply_id}/status")
def update_status(supply_id: str, update: StatusUpdate) -> Supply:
    supply = set_status(supply_id, update.status, update.note)
    if supply is None:
        raise HTTPException(status_code=404, detail="No saved supply with that id")
    return supply
