import pytest
from fastapi.testclient import TestClient

from lifelane.app import app
from lifelane.core import extract, store
from lifelane.core.models import Need, SourceType, Status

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
    assert r.status_code == 200 and "Coordinator desk" in r.text


def test_set_status_and_filter(saved):
    r = client.post(f"/coordinators/api/supplies/{saved.id}/status", json={"status": "open", "note": "Called, open till 1"})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "open" and body["status_note"] == "Called, open till 1" and body["status_updated_at"]
    assert [s["id"] for s in client.get("/coordinators/api/supplies", params={"city": CITY, "status": "open"}).json()] == [saved.id]
    assert client.get("/coordinators/api/supplies", params={"city": CITY, "status": "unverified"}).json() == []
    # Residents see the coordinator's update on their saved feed.
    resident = client.get("/residents/api/saved", params={"city": CITY, "need": "food"}).json()
    assert resident["supplies"][0]["status"] == "open"


def test_summary_counts_and_gaps(saved):
    s = client.get("/coordinators/api/summary", params={"city": CITY}).json()
    assert s["counts"]["food"]["unverified"] == 1 and s["to_review"] == 1
    assert set(s["gaps"]) == {"food", "medicine"}
    store.set_status(saved.id, Status.open)
    s = client.get("/coordinators/api/summary", params={"city": CITY}).json()
    assert s["gaps"] == ["medicine"] and s["to_review"] == 0


def test_bad_updates_are_rejected(saved):
    assert client.post("/coordinators/api/supplies/missing/status", json={"status": "open"}).status_code == 404
    assert client.post(f"/coordinators/api/supplies/{saved.id}/status", json={"status": "great"}).status_code == 422
    assert client.post(f"/coordinators/api/supplies/{saved.id}/status", json={"status": "open", "note": "x" * 201}).status_code == 422
    assert client.get("/coordinators/api/summary", params={"city": "<script>"}).status_code == 422
