from fastapi.testclient import TestClient

from app.main import app


def test_login_returns_viewer_token():
    response = TestClient(app).post(
        "/api/auth/login",
        json={"username": "viewer", "password": "scems-viewer-demo"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["user"] == {"username": "viewer", "role": "viewer"}


def test_login_rejects_wrong_password():
    response = TestClient(app).post(
        "/api/auth/login",
        json={"username": "viewer", "password": "wrong"},
    )
    assert response.status_code == 401


def test_chat_requires_authentication():
    response = TestClient(app).post(
        "/api/assistant/chat", json={"question": "energy summary"}
    )
    assert response.status_code == 401


def test_viewer_cannot_run_operator_action():
    login = TestClient(app).post(
        "/api/auth/login",
        json={"username": "viewer", "password": "scems-viewer-demo"},
    )
    token = login.json()["access_token"]
    response = TestClient(app).post(
        "/api/automation/weekly-report",
        headers={"Authorization": f"Bearer {token}"},
        json={"week_start": "2026-11-23T00:00:00+07:00"},
    )
    assert response.status_code == 403
