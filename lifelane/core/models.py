"""The shared result format. Residents and coordinators both build on this."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel


class Need(str, Enum):
    food = "food"
    medicine = "medicine"


class Status(str, Enum):
    unverified = "unverified"  # every web result starts here
    open = "open"  # only a coordinator can set the rest
    closed = "closed"
    out_of_stock = "out_of_stock"


class SourceType(str, Enum):
    official = "official"  # government site
    organization = "organization"  # .org or a known relief organisation
    news = "news"
    other = "other"


class Supply(BaseModel):
    id: str
    city: str
    need: Need
    kind: str  # "place" (somewhere to go) or "guidance" (what to do, who to call)
    name: str
    summary: str = ""
    address: str | None = None
    phone: str | None = None
    hours: str | None = None  # as posted by the source, never "open now"
    source_url: str
    source_title: str = ""
    source_type: SourceType = SourceType.other
    source_date: str | None = None  # None means the source gave no date
    checked_at: str  # UTC, ISO 8601
    status: Status = Status.unverified
    status_note: str = ""
    status_updated_at: str | None = None


class SupplyResult(BaseModel):
    city: str
    need: Need
    supplies: list[Supply]
    from_saved: bool = False  # True when nothing new was searched
    message: str = ""  # plain-language notice to show the user, if any
