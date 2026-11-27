from __future__ import annotations

import os
import tempfile
import time
from io import BytesIO
from pathlib import Path

import pytest

_TMP_ROOT = Path(tempfile.mkdtemp(prefix="medatlas-test-"))
os.environ["MEDATLAS_ENVIRONMENT"] = "test"
os.environ["MEDATLAS_DATABASE_URL"] = f"sqlite:///{(_TMP_ROOT / 'test.db').as_posix()}"
os.environ["MEDATLAS_DATA_DIR"] = str(_TMP_ROOT / "data")
os.environ["MEDATLAS_STORAGE_LOCAL_DIR"] = str(_TMP_ROOT / "storage")
os.environ["MEDATLAS_TASK_DISPATCHER"] = "local"
os.environ["MEDATLAS_OCR_DEVICE"] = "cpu"
os.environ["MEDATLAS_SECRET_KEY"] = "test-only-secret-key-with-at-least-32-characters"
os.environ["MEDATLAS_BOOTSTRAP_ADMIN_PASSWORD"] = ""
os.environ["MEDATLAS_LOG_LEVEL"] = "WARNING"

from fastapi.testclient import TestClient  # noqa: E402

from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base, User  # noqa: E402
from app.models.enums import Role  # noqa: E402
from app.security.passwords import hash_password  # noqa: E402

PASSWORD = "TestPass123!"
USERS = {
    "admin": ("admin_test", Role.ADMIN),
    "researcher": ("researcher_test", Role.RESEARCHER),
    "reviewer": ("reviewer_test", Role.REVIEWER),
    "viewer": ("viewer_test", Role.VIEWER),
}


@pytest.fixture(scope="session", autouse=True)
def _schema() -> None:
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        for username, role in USERS.values():
            if db.query(User).filter_by(username=username).first() is None:
                db.add(
                    User(
                        username=username,
                        password_hash=hash_password(PASSWORD),
                        email=f"{username}@example.invalid",
                        full_name=username.title(),
                        role=role.value,
                    )
                )
        db.commit()
    finally:
        db.close()
    yield
    engine.dispose()


@pytest.fixture(scope="session")
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


def _headers(client: TestClient, username: str) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"username": username, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture(scope="session")
def admin_headers(client: TestClient) -> dict[str, str]:
    return _headers(client, USERS["admin"][0])


@pytest.fixture(scope="session")
def researcher_headers(client: TestClient) -> dict[str, str]:
    return _headers(client, USERS["researcher"][0])


@pytest.fixture(scope="session")
def reviewer_headers(client: TestClient) -> dict[str, str]:
    return _headers(client, USERS["reviewer"][0])


@pytest.fixture(scope="session")
def viewer_headers(client: TestClient) -> dict[str, str]:
    return _headers(client, USERS["viewer"][0])


@pytest.fixture(scope="session")
def any_headers(researcher_headers: dict[str, str]) -> dict[str, str]:
    return researcher_headers


def text_pdf_bytes() -> bytes:
    from reportlab.pdfgen import canvas

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=(612, 792))
    pdf.setFont("Helvetica", 14)
    pdf.drawString(72, 692, "Patient Name: Alice")
    pdf.drawString(72, 662, "Gender: Female")
    pdf.drawString(72, 632, "Age: 42")
    pdf.drawString(72, 602, "Exam Date: 2026-01-15")
    pdf.drawString(72, 572, "Diagnosis: Hypertension")
    pdf.setFont("Helvetica", 12)
    pdf.drawString(72, 522, "Test   Item      Result    Unit")
    pdf.drawString(72, 502, "WBC")
    pdf.drawString(200, 502, "6.2")
    pdf.drawString(280, 502, "10^9/L")
    pdf.drawString(72, 482, "RBC")
    pdf.drawString(200, 482, "4.8")
    pdf.drawString(280, 482, "10^12/L")
    pdf.showPage()
    pdf.setFont("Helvetica", 14)
    pdf.drawString(72, 692, "Page two: follow-up notes.")
    pdf.drawString(72, 662, "Blood pressure stable.")
    pdf.save()
    return buffer.getvalue()


def ocr_image_bytes() -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("RGB", (1000, 320), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=60)
    for candidate in (
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ):
        try:
            font = ImageFont.truetype(candidate, 60)
            break
        except OSError:
            continue
    draw.text((40, 30), "MEDATLAS OCR TEST", fill="black", font=font)
    draw.text((40, 120), "PATIENT NAME: BOB", fill="black", font=font)
    draw.text((40, 210), "SAMPLE 12345", fill="black", font=font)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def wait_for_task(
    client: TestClient, headers: dict[str, str], task_id: str, timeout: float = 120.0
) -> dict:
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        response = client.get(f"/api/v1/tasks/{task_id}", headers=headers)
        assert response.status_code == 200, response.text
        last = response.json()
        if last["status"] in {"succeeded", "failed", "cancelled"}:
            return last
        time.sleep(0.2)
    raise AssertionError(f"Task did not finish in {timeout}s: {last}")
