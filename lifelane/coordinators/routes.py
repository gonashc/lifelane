"""Coordinator side (Shyam). Starter only: build the page and the update route here.

Useful calls:
    list_supplies()                      everything saved, all cities
    list_supplies("Atlanta, GA")         one city
    find_supplies("Atlanta, GA", "food") live search, saves the results
    set_status(id, Status.out_of_stock, "Restock due 4 pm")
"""

from fastapi import APIRouter

from lifelane.core.models import Supply
from lifelane.core.store import list_supplies

router = APIRouter()


@router.get("/api/supplies")
def supplies() -> list[Supply]:
    return list_supplies()
