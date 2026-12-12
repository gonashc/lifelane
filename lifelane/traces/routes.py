"""See what each search did: calls, timing, tokens, cost and rejected items."""

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

from lifelane.core.tracing import recent

router = APIRouter()


@router.get("", include_in_schema=False)
def page() -> FileResponse:
    return FileResponse(Path(__file__).with_name("page.html"))


@router.get("/api/recent")
def traces() -> list[dict]:
    return recent()
