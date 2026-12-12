import pytest

from lifelane.core import extract, search, service, store
from lifelane.core.models import Need, SourceType, Status
from lifelane.core.sources import source_type

CITY = "Atlanta, GA"
SOURCES = [{"url": "https://example.gov/food", "title": "Food", "date": None, "type": SourceType.official,
            "text": "Test Pantry, 12 Oak Street NW, (404) 555-0100. Open Mon 9 AM - 1 PM. Bring photo ID to collect food."}]


def item(**kw):
    base = dict(source_id=0, kind="place", name="Test Pantry", summary="Free food.", address="12 Oak Street NW",
                phone="404-555-0100", hours="Mon 9 AM - 1 PM", evidence="Bring photo ID to collect food.")
    return extract._Item(**{**base, **kw})


@pytest.fixture(autouse=True)
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("LIFELANE_DB", str(tmp_path / "t.db"))


def build(*items):
    return extract.to_supplies(CITY, Need.food, SOURCES, list(items))


def test_supported_details_are_kept_and_start_unverified():
    s = build(item())[0]
    assert (s.address, s.phone, s.hours) == ("12 Oak Street NW", "404-555-0100", "Mon 9 AM - 1 PM")
    assert s.status is Status.unverified


def test_invented_details_are_dropped():
    s = build(item(phone="404-555-9999", hours="24 hours"))[0]
    assert s.phone is None and s.hours is None
    assert build(item(address="99 Fake Road", phone=None)) == []
    assert build(item(source_id=7)) == []
    assert build(item(kind="guidance", evidence="Pharmacies must refill anything.")) == []


def test_source_type_is_not_fooled_by_lookalikes():
    assert source_type("https://dph.georgia.gov/x") is SourceType.official
    assert source_type("https://georgia.gov.example.com/x") is SourceType.other


def test_coordinator_status_survives_a_new_search():
    supplies = build(item())
    store.save_supplies(CITY, Need.food, supplies)
    store.set_status(supplies[0].id, Status.out_of_stock, "Back at 4 pm")
    store.save_supplies(CITY, Need.food, build(item()))
    saved = store.list_supplies("atlanta ga", Need.food)
    assert len(saved) == 1 and saved[0].status is Status.out_of_stock and saved[0].status_note == "Back at 4 pm"
    assert store.set_status("missing", Status.open) is None


def test_failed_search_falls_back_to_saved_results(monkeypatch):
    store.save_supplies(CITY, Need.food, build(item()))

    def fail(*_):
        raise RuntimeError("down")

    monkeypatch.setattr(search, "search", fail)
    result = service.find_supplies(CITY, Need.food, refresh=True)
    assert len(result.supplies) == 1 and "isn't working" in result.message


def test_trace_records_steps_checks_and_errors(monkeypatch):
    from lifelane.core import tracing

    class FakeTavily:
        def search(self, query, **_):
            if "assistance" in query:
                raise TimeoutError("secret detail")
            return {"results": []}

    monkeypatch.setattr(search, "TavilyClient", FakeTavily)
    assert service.find_supplies(CITY, Need.food, refresh=True).supplies == []
    t = tracing.recent()[0]
    assert t["info"]["city"] == CITY and len(t["spans"]) == 2
    failed = next(s for s in t["spans"] if not s["ok"])
    assert failed["info"]["error"] == "TimeoutError" and "secret" not in str(t)

    stats = {}
    extract.to_supplies(CITY, Need.food, SOURCES, [item(), item(hours="24 hours"), item(address="99 Fake Road", phone=None)], stats)
    assert stats == {"suggested": 3, "kept": 1, "rejected": 1, "duplicates": 1, "details_removed": 1}


def test_broken_trace_storage_does_not_break_a_search(monkeypatch):
    from lifelane.core import tracing

    def broken():
        raise OSError

    store.save_supplies(CITY, Need.food, build(item()))
    monkeypatch.setattr(tracing, "_db", broken)
    assert len(service.find_supplies(CITY, Need.food).supplies) == 1
