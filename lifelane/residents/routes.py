"""Resident side."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse

from lifelane.core.models import Need, SupplyResult
from lifelane.core.service import find_supplies
from lifelane.core.store import list_supplies

router = APIRouter()
City = Annotated[str, Query(min_length=2, max_length=80, pattern=r"^[^\W\d_][\w .,'\-]*$")]


@router.get("", include_in_schema=False)
def page() -> FileResponse:
    return FileResponse(Path(__file__).with_name("page.html"))


@router.get("/api/supplies")
def supplies(city: City, need: Need, refresh: bool = False) -> SupplyResult:
    """Live search, or saved results if they are recent. Takes up to a minute."""
    return find_supplies(city, need, refresh)


@router.get("/api/saved")
def saved(city: City, need: Need) -> SupplyResult:
    """Saved results with the latest coordinator updates. Instant and free, so safe to poll."""
    return SupplyResult(city=city, need=need, supplies=list_supplies(city, need), from_saved=True)
