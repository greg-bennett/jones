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
    assert "Presales Workbench" in client.get("/").text
