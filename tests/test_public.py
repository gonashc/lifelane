import pytest
from fastapi.testclient import TestClient

from lifelane import public
from lifelane.app import app
from lifelane.core.models import Need, SupplyResult
from lifelane.residents import routes

SEARCH = "/residents/api/supplies?city=Atlanta, GA&need=food"
TEAM_ONLY = ["/coordinators", "/coordinators/api/supplies?city=Atlanta, GA&need=food", "/traces", "/traces/api/recent", "/docs", "/openapi.json"]


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("LIFELANE_DB", str(tmp_path / "t.db"))
    monkeypatch.setenv("LIFELANE_PUBLIC", "1")
    monkeypatch.delenv("LIFELANE_PASSWORD", raising=False)
    monkeypatch.setattr(routes, "find_supplies", lambda city, need, refresh: SupplyResult(city=city, need=Need(need), supplies=[]))
    public._searches.clear()
    return TestClient(app)


def test_visitors_get_residents_but_not_team_pages(client):
    assert client.get("/residents").status_code == 200
    assert all(client.get(p).status_code == 403 for p in TEAM_ONLY)
    assert client.post("/coordinators/api/search", json={"city": "Atlanta, GA", "need": "food"}).status_code == 403
    assert client.post("/coordinators/api/supplies/x/status", json={"status": "open"}).status_code == 403


def test_team_password(client, monkeypatch):
    monkeypatch.setenv("LIFELANE_PASSWORD", "test-only-value")
    assert client.get("/traces").status_code == 401
    assert client.get("/traces", auth=("team", "wrong")).status_code == 401
    assert client.get("/traces", auth=("team", "test-only-value")).status_code == 200


def test_live_searches_are_capped(client):
    codes = [client.get(SEARCH).status_code for _ in range(public.SEARCHES_PER_HOUR + 1)]
    assert codes == [200] * public.SEARCHES_PER_HOUR + [429]


def test_local_app_is_unchanged(client, monkeypatch):
    monkeypatch.delenv("LIFELANE_PUBLIC")
    assert client.get("/traces").status_code == 200
