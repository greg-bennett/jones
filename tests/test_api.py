import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    with TestClient(app) as c:
        yield c


def test_first_run_has_demo_data(client):
    assert len(client.get("/api/opportunities").json()) == 5


def test_request_lifecycle(client):
    res = client.post("/api/requests", json={"title": "New demo"})
    assert res.status_code == 201
    rid = res.json()["id"]
    assert client.patch(f"/api/requests/{rid}", json={"status": "Done"}).json()["status"] == "Done"
    assert client.delete(f"/api/requests/{rid}").status_code == 200
    assert client.patch(f"/api/requests/{rid}", json={}).status_code == 404


def test_validation_error(client):
    assert client.post("/api/requests", json={"title": ""}).status_code == 422


def test_reset_needs_confirmation(client):
    assert client.post("/api/demo/reset", json={}).status_code == 422


def test_ui_is_served(client):
    assert "Jones" in client.get("/").text


def test_every_api_route_checks_the_user():
    from fastapi.routing import APIRoute

    from app.auth import current_user

    def calls(dependant):
        for dep in dependant.dependencies:
            yield dep.call
            yield from calls(dep)

    routes = [r for r in app.routes if isinstance(r, APIRoute) and r.path.startswith("/api/")]
    assert routes
    for route in routes:
        assert current_user in calls(route.dependant), route.path


def test_user_admin_is_hidden_while_switched_off(client, monkeypatch):
    monkeypatch.delenv("JONES_AUTH", raising=False)
    assert client.get("/api/users").status_code == 404


def test_api_locks_if_switched_on_without_sign_in(client, monkeypatch):
    monkeypatch.setenv("JONES_AUTH", "on")
    assert client.get("/api/opportunities").status_code == 401


def test_roles_are_enforced_over_http(client, monkeypatch):
    from app.auth import User, current_user

    monkeypatch.setenv("JONES_AUTH", "on")
    app.dependency_overrides[current_user] = lambda: User("boss", "manager")
    try:
        opp = client.get("/api/opportunities").json()[0]["id"]
        assert client.patch(f"/api/opportunities/{opp}", json={"name": "x"}).status_code == 403
        assert client.post("/api/demo/reset", json={"confirm": True}).status_code == 403
        assert client.get("/api/users").status_code == 403
    finally:
        app.dependency_overrides.clear()
