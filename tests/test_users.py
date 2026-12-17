import sqlite3

import pytest

from app import auth, db, service, users
from app.auth import LOCAL, Forbidden, User

ALICE = User("alice", "architect")
BOB = User("bob", "architect")
BOSS = User("boss", "manager")


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("JONES_AUTH", raising=False)
    db.migrate()


@pytest.fixture
def alices():
    opp = service.create_opportunity(ALICE, {"account": "Acme", "name": "Refresh"})
    req = service.create_request(ALICE, {"title": "Demo", "opportunity_id": opp["id"]})
    return opp["id"], req["id"]


def test_off_by_default():
    assert auth.current_user() == LOCAL


def test_switching_on_without_sign_in_fails_closed(monkeypatch):
    monkeypatch.setenv("JONES_AUTH", "on")
    with pytest.raises(auth.Unauthorized):
        auth.current_user()


def test_architects_cannot_see_each_others_work(alices):
    opp, req = alices
    assert service.list_opportunities(BOB) == [] and service.list_requests(BOB) == []
    for call in [
        lambda: service.update_opportunity(BOB, opp, {"name": "Mine now"}),
        lambda: service.delete_opportunity(BOB, opp),
        lambda: service.update_request(BOB, req, {"status": "Done"}),
        lambda: service.delete_request(BOB, req),
        lambda: service.create_request(BOB, {"title": "Sneaky", "opportunity_id": opp}),
    ]:
        with pytest.raises(service.NotFound):
            call()


def test_manager_can_read_but_not_change(alices):
    opp, req = alices
    assert [o["id"] for o in service.list_opportunities(BOSS)] == [opp]
    assert [r["id"] for r in service.list_requests(BOSS)] == [req]
    for call in [
        lambda: service.update_opportunity(BOSS, opp, {"name": "Nope"}),
        lambda: service.delete_opportunity(BOSS, opp),
        lambda: service.update_request(BOSS, req, {"status": "Done"}),
        lambda: service.delete_request(BOSS, req),
        lambda: service.create_request(BOSS, {"title": "x", "opportunity_id": opp}),
    ]:
        with pytest.raises(Forbidden):
            call()


def test_admin_can_change_anyones_and_ownership_stays_put(alices):
    opp, req = alices
    changed = service.update_opportunity(LOCAL, opp, {"account": "Globex"})
    assert changed["owner"] == "alice"
    with db.connect() as conn:
        assert conn.execute("SELECT owner FROM accounts WHERE name = 'Globex'").fetchone()[0] == "alice"


def test_my_day_is_personal_even_for_admins(alices):
    day = service.my_day(LOCAL)
    assert day["no_next_step"] == []
    assert len(service.my_day(ALICE)["no_next_step"]) == 1


def test_only_admins_manage_users():
    for who in [ALICE, BOSS]:
        with pytest.raises(Forbidden):
            users.list_users(who)


def test_add_user_and_change_role():
    u = users.create_user(LOCAL, {"username": "Alice", "name": "Alice"})
    assert u["username"] == "alice" and u["role"] == "architect"
    assert users.update_user(LOCAL, u["id"], {"role": "manager"})["role"] == "manager"
    with pytest.raises(service.Invalid):
        users.create_user(LOCAL, {"username": "alice", "name": "Again"})
    with pytest.raises(service.Invalid):
        users.update_user(LOCAL, u["id"], {"role": "emperor"})


@pytest.mark.parametrize("change", [{"role": "architect"}, {"active": False}])
def test_cannot_lose_the_last_admin(change):
    with pytest.raises(service.Invalid):
        users.update_user(LOCAL, 1, change)
    [me] = users.list_users(LOCAL)
    assert me["role"] == "admin" and me["active"] == 1


def test_existing_v1_data_survives_the_upgrade(tmp_path, monkeypatch):
    old = tmp_path / "old"
    old.mkdir()
    monkeypatch.setenv("DATA_DIR", str(old))
    conn = sqlite3.connect(db.db_path())
    conn.executescript(db.MIGRATIONS[0] + """
        INSERT INTO accounts (name) VALUES ('Acme');
        INSERT INTO opportunities (account_id, name) VALUES (1, 'Existing deal');
        INSERT INTO requests (opportunity_id, title) VALUES (1, 'Existing task');
        PRAGMA user_version = 1;
    """)
    conn.close()
    assert db.migrate() is False
    assert [o["name"] for o in service.list_opportunities(LOCAL)] == ["Existing deal"]
    assert [r["title"] for r in service.list_requests(LOCAL)] == ["Existing task"]
