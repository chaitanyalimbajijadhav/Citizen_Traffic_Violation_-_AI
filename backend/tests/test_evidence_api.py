import pytest
from fastapi import HTTPException


PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"valid-test-content"
MP4_BYTES = b"\x00\x00\x00\x18ftypisom" + b"valid-test-content"
WEBP_BYTES = b"RIFF\x04\x00\x00\x00WEBP" + b"valid-test-content"
AVI_BYTES = b"RIFF\x04\x00\x00\x00AVI " + b"valid-test-content"


def _create_report(client, token):
    response = client.post(
        "/api/violations",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "vehicle_number": "MH12AB1234",
            "violation_type": "no_helmet",
            "latitude": 19.0,
            "longitude": 72.0,
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


@pytest.mark.parametrize(
    ("name", "mime", "content"),
    [
        ("../helmet.png", "image/png", PNG_BYTES),
        ("clip.mp4", "video/mp4", MP4_BYTES),
        ("capture.webp", "application/octet-stream", WEBP_BYTES),
        ("clip.avi", "application/octet-stream", AVI_BYTES),
    ],
)
def test_image_and_video_upload_are_stored_and_retrievable(
    client, citizen, name, mime, content
):
    _, token = citizen
    report_id = _create_report(client, token)
    response = client.post(
        f"/api/evidence/upload/{report_id}",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": (name, content, mime)},
    )
    assert response.status_code == 201
    evidence = response.json()
    assert evidence["file_name"] in {
        "helmet.png",
        "clip.mp4",
        "capture.webp",
        "clip.avi",
    }
    assert "storage_key" not in evidence
    assert "path" not in evidence

    download = client.get(
        f"/api/evidence/{evidence['id']}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert download.status_code == 200
    assert download.content == content


def test_offline_ocr_upload_creates_inline_result(client, citizen, rto, monkeypatch):
    _, citizen_token = citizen
    _, rto_token = rto
    report_id = _create_report(client, citizen_token)

    def unavailable_ocr_queue(*_args):
        raise HTTPException(
            status_code=503,
            detail="OCR processing queue is unavailable",
        )

    monkeypatch.setattr(
        "app.api.evidence.enqueue_ocr_job",
        unavailable_ocr_queue,
    )

    response = client.post(
        f"/api/evidence/upload/{report_id}",
        headers={"Authorization": f"Bearer {citizen_token}"},
        files={"file": ("plate.png", PNG_BYTES, "image/png")},
    )

    assert response.status_code == 201
    assert response.json()["ocr_job_status"] == "COMPLETED"

    ocr_response = client.get(
        f"/api/processing/reports/{report_id}/ocr-results",
        headers={"Authorization": f"Bearer {rto_token}"},
    )
    assert ocr_response.status_code == 200
    assert len(ocr_response.json()) == 1
    assert ocr_response.json()[0]["processing_status"] == "NEEDS_REVIEW"


def test_evidence_rejects_mismatched_mime_and_oversized_file(
    client, citizen, monkeypatch
):
    _, token = citizen
    report_id = _create_report(client, token)
    headers = {"Authorization": f"Bearer {token}"}

    wrong_type = client.post(
        f"/api/evidence/upload/{report_id}",
        headers=headers,
        files={"file": ("file.png", PNG_BYTES, "text/plain")},
    )
    assert wrong_type.status_code == 400

    invalid_signature = client.post(
        f"/api/evidence/upload/{report_id}",
        headers=headers,
        files={"file": ("file.png", b"not-a-png", "image/png")},
    )
    assert invalid_signature.status_code == 400

    from app.core.config import settings

    monkeypatch.setattr(settings, "max_evidence_size_bytes", 16)
    too_large = client.post(
        f"/api/evidence/upload/{report_id}",
        headers=headers,
        files={"file": ("file.png", PNG_BYTES, "image/png")},
    )
    assert too_large.status_code == 413


def test_evidence_access_is_limited_to_report_owner(client, citizen, db_factory):
    _, owner_token = citizen
    report_id = _create_report(client, owner_token)
    upload = client.post(
        f"/api/evidence/upload/{report_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
        files={"file": ("evidence.png", PNG_BYTES, "image/png")},
    )
    assert upload.status_code == 201

    other = client.post(
        "/api/auth/register",
        json={
            "name": "Other",
            "email": "other@example.com",
            "password": "strong-password-123",
        },
    )
    from app.core.security import create_access_token

    other_token = create_access_token(
        {"sub": str(other.json()["id"]), "role": "CITIZEN"}
    )
    denied = client.get(
        f"/api/evidence/{upload.json()['id']}",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert denied.status_code == 403


def test_report_evidence_list_requires_admin_or_rto_and_returns_empty(
    client, citizen, admin, rto
):
    _, citizen_token = citizen
    _, admin_token = admin
    _, rto_token = rto
    report_id = _create_report(client, citizen_token)

    unauthenticated = client.get(f"/api/evidence/reports/{report_id}")
    assert unauthenticated.status_code == 401

    citizen_response = client.get(
        f"/api/evidence/reports/{report_id}",
        headers={"Authorization": f"Bearer {citizen_token}"},
    )
    assert citizen_response.status_code == 403

    admin_response = client.get(
        f"/api/evidence/reports/{report_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_response.status_code == 200
    assert admin_response.json() == []

    rto_response = client.get(
        f"/api/evidence/reports/{report_id}",
        headers={"Authorization": f"Bearer {rto_token}"},
    )
    assert rto_response.status_code == 200
    assert rto_response.json() == []


def test_report_evidence_list_is_scoped_and_excludes_storage_internals(
    client, citizen, admin
):
    _, citizen_token = citizen
    _, admin_token = admin
    first_report_id = _create_report(client, citizen_token)
    second_report_id = _create_report(client, citizen_token)
    headers = {"Authorization": f"Bearer {citizen_token}"}

    first_upload = client.post(
        f"/api/evidence/upload/{first_report_id}",
        headers=headers,
        files={"file": ("first.png", PNG_BYTES, "image/png")},
    )
    second_upload = client.post(
        f"/api/evidence/upload/{second_report_id}",
        headers=headers,
        files={"file": ("second.png", PNG_BYTES, "image/png")},
    )
    assert first_upload.status_code == 201
    assert second_upload.status_code == 201

    response = client.get(
        f"/api/evidence/reports/{first_report_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    listed_evidence = response.json()
    assert [item["id"] for item in listed_evidence] == [first_upload.json()["id"]]
    assert listed_evidence[0]["report_id"] == first_report_id
    assert listed_evidence[0]["file_name"] == "first.png"
    assert "storage_key" not in listed_evidence[0]
    assert "path" not in listed_evidence[0]

    download = client.get(
        f"/api/evidence/{listed_evidence[0]['id']}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert download.status_code == 200
    assert download.content == PNG_BYTES


def test_report_evidence_list_returns_not_found_for_unknown_report(
    client, admin
):
    _, admin_token = admin
    response = client.get(
        "/api/evidence/reports/99999",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 404
