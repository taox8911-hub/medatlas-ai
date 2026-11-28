from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_is_public(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"


def test_readiness_checks_database_and_storage(client: TestClient) -> None:
    response = client.get("/health/ready")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["ready"] is True
    assert body["checks"]["database"]["ok"] is True
    assert body["checks"]["storage"]["ok"] is True


def test_login_and_me(client: TestClient, admin_headers: dict[str, str]) -> None:
    response = client.get("/api/v1/auth/me", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "admin_test"
    assert body["role"] == "admin"
    assert "password" not in body and "password_hash" not in body


def test_login_rejects_bad_password(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login", json={"username": "admin_test", "password": "wrong-password"}
    )
    assert response.status_code == 401
    assert "detail" in response.json()


def test_protected_endpoint_requires_token(client: TestClient) -> None:
    response = client.get("/api/v1/documents")
    assert response.status_code == 401


def test_viewer_cannot_upload(client: TestClient, viewer_headers: dict[str, str]) -> None:
    response = client.post(
        "/api/v1/documents",
        headers=viewer_headers,
        files={"file": ("note.txt", b"not medical", "text/plain")},
    )
    assert response.status_code == 403


def test_admin_only_user_listing(client: TestClient, researcher_headers: dict[str, str]) -> None:
    response = client.get("/api/v1/users", headers=researcher_headers)
    assert response.status_code == 403


def test_system_info_is_honest_about_features(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    response = client.get("/api/v1/system/info", headers=admin_headers)
    assert response.status_code == 200, response.text
    body = response.json()
    features = {feature["key"]: feature for feature in body["features"]}
    assert features["ecg_digitization"]["status"] == "implemented_tested"
    assert features["ecg_digitization"]["endpoints"]
    assert features["monai"]["status"] == "not_implemented"
    assert features["ocr_pdf_text"]["status"] == "implemented_tested"
    assert "gpus" in body["gpu"]
    assert body["ocr"]["engine"] == "rapidocr"
