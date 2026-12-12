import pytest
from fastapi.testclient import TestClient

from lifelane.app import app
from lifelane.core import extract, store
from lifelane.core.models import Need, SourceType

CITY = "Atlanta, GA"
SOURCES = [{"url": "https://example.gov/food", "title": "Food", "date": None, "type": SourceType.official,
            "text": "Test Pantry, 12 Oak Street NW, (404) 555-0100. Open Mon 9 AM - 1 PM."}]
client = TestClient(app)


@pytest.fixture(autouse=True)
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("LIFELANE_DB", str(tmp_path / "t.db"))


@pytest.fixture
def saved():
    item = extract._Item(source_id=0, kind="place", name="Test Pantry", summary="Free food.", address="12 Oak Street NW",
                         phone="404-555-0100", hours=None, evidence="Test Pantry")
    supplies = extract.to_supplies(CITY, Need.food, SOURCES, [item])
    store.save_supplies(CITY, Need.food, supplies)
    return supplies[0]


def test_page_loads():
    r = client.get("/coordinators")
    assert r.status_code == 200 and "Confirm which places are open" in r.text


def test_status_update_saves(saved):
    r = client.post(f"/coordinators/api/supplies/{saved.id}/status", json={"status": "out_of_stock", "note": "Restock due 4 pm"})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "out_of_stock" and body["status_note"] == "Restock due 4 pm" and body["status_updated_at"]
    assert client.get("/coordinators/api/supplies", params={"city": CITY, "need": "food"}).json()[0]["status"] == "out_of_stock"
    # Residents see the coordinator's update on the feed their page polls.
    resident = client.get("/residents/api/saved", params={"city": CITY, "need": "food"}).json()
    assert resident["supplies"][0]["status_note"] == "Restock due 4 pm"


def test_unknown_id_returns_404():
    assert client.post("/coordinators/api/supplies/missing/status", json={"status": "open"}).status_code == 404


def test_invalid_input_is_rejected(saved):
    url = f"/coordinators/api/supplies/{saved.id}/status"
    assert client.post(url, json={"status": "great"}).status_code == 422
    assert client.post(url, json={"status": "open", "note": "x" * 201}).status_code == 422
    assert client.get("/coordinators/api/supplies", params={"city": "<script>", "need": "food"}).status_code == 422
    assert client.post("/coordinators/api/search", json={"city": "<script>", "need": "food"}).status_code == 422
