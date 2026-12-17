from datetime import date, timedelta

import pytest

from app import db, seed, service
from app.auth import LOCAL


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert db.migrate() is True


def make_opp(**extra):
    return service.create_opportunity(LOCAL, {"account": "Acme", "name": "Refresh", **extra})


def test_migrate_is_idempotent():
    make_opp()
    assert db.migrate() is False
    assert len(service.list_opportunities(LOCAL)) == 1


def test_opportunity_crud():
    opp = make_opp(value=1000)
    assert opp["stage"] == "Qualify" and opp["account"] == "Acme"
    opp = service.update_opportunity(LOCAL, opp["id"], {"stage": "Validate", "account": "Globex"})
    assert opp["stage"] == "Validate" and opp["account"] == "Globex"
    service.delete_opportunity(LOCAL, opp["id"])
    assert service.list_opportunities(LOCAL) == []


def test_deleting_an_opportunity_keeps_its_requests():
    opp = make_opp()
    req = service.create_request(LOCAL, {"title": "Demo", "opportunity_id": opp["id"]})
    service.delete_opportunity(LOCAL, opp["id"])
    [kept] = service.list_requests(LOCAL)
    assert kept["id"] == req["id"] and kept["opportunity_id"] is None


@pytest.mark.parametrize("data", [
    {"title": ""}, {"title": "x", "status": "Nope"}, {"title": "x", "due_date": "tomorrow"},
    {"title": "x", "priority": "Urgent"}, {"title": "x", "opportunity_id": "1"},
])
def test_invalid_requests_are_rejected(data):
    with pytest.raises(service.Invalid):
        service.create_request(LOCAL, data)


def test_unknown_ids():
    with pytest.raises(service.NotFound):
        service.update_request(LOCAL, 999, {"status": "Done"})
    with pytest.raises(service.NotFound):
        service.create_request(LOCAL, {"title": "x", "opportunity_id": 999})


def test_failed_create_does_not_leave_an_account_behind():
    with pytest.raises(service.Invalid):
        service.create_opportunity(LOCAL, {"account": "Acme"})
    with db.connect() as conn:
        assert conn.execute("SELECT count(*) FROM accounts").fetchone()[0] == 0


def test_my_day_buckets():
    today = date(2026, 12, 17)
    def add(title, offset, status="New"):
        service.create_request(LOCAL, {"title": title, "status": status,
                                "due_date": (today + timedelta(days=offset)).isoformat()})
    add("late", -1); add("now", 0); add("tomorrow", 1); add("day 7", 7); add("day 8", 8)
    add("done", -1, "Done"); add("waiting", -1, "Waiting on others")
    make_opp(close_date="2027-01-16")
    make_opp(name="Closed", stage="Closed won", close_date="2026-12-20")
    make_opp(name="Has step", next_step="Call", close_date="2027-01-17")
    day = service.my_day(LOCAL, today.isoformat())
    assert [r["title"] for r in day["overdue"]] == ["late"]
    assert [r["title"] for r in day["due_today"]] == ["now"]
    assert [r["title"] for r in day["waiting"]] == ["waiting"]
    assert [r["title"] for r in day["this_week"]] == ["tomorrow", "day 7"]
    assert [o["name"] for o in day["closing_soon"]] == ["Refresh"]
    assert [o["name"] for o in day["no_next_step"]] == ["Refresh"]


def test_demo_reset_is_repeatable():
    seed.reset()
    seed.reset()
    assert len(service.list_opportunities(LOCAL)) == 5
    assert len(service.list_requests(LOCAL)) == 8


def test_new_task_can_create_its_project():
    req = service.create_request(LOCAL, {"title": "Book discovery call", "new_opportunity": {
        "account": "Initech", "name": "Storage refresh", "description": "Replace two arrays"}})
    [opp] = service.list_opportunities(LOCAL)
    assert req["opportunity_id"] == opp["id"] and req["account"] == "Initech"
    assert opp["description"] == "Replace two arrays"


@pytest.mark.parametrize("data", [
    {"title": "", "new_opportunity": {"account": "Initech", "name": "Storage refresh"}},
    {"title": "x", "due_date": "soon", "new_opportunity": {"account": "Initech", "name": "Storage"}},
    {"title": "x", "new_opportunity": {"account": "", "name": "Storage"}},
    {"title": "x", "new_opportunity": {"account": "Initech", "name": ""}},
])
def test_rejected_task_leaves_no_project_behind(data):
    with pytest.raises(service.Invalid):
        service.create_request(LOCAL, data)
    assert service.list_opportunities(LOCAL) == [] and service.list_requests(LOCAL) == []
    with db.connect() as conn:
        assert conn.execute("SELECT count(*) FROM accounts").fetchone()[0] == 0
