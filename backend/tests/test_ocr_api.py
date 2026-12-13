import sys
from pathlib import Path

import redis

from app.core.config import settings
from app.services.processing_service import enqueue_ocr_job
from pydantic import SecretStr

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ai-service" / "tests"))
from fake_redis import FakeRedis


def _create_report(client, token, vehicle_number="MH12AB1234"):
    response = client.post(
        "/api/violations",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "vehicle_number": vehicle_number,
            "violation_type": "no_helmet",
            "latitude": 19.0,
            "longitude": 72.0,
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_ocr_results_are_report_scoped_and_admin_rto_authorized(
    client, citizen, admin, rto
):
    _, citizen_token = citizen
    _, admin_token = admin
    _, rto_token = rto
    report_id = _create_report(client, citizen_token)
    endpoint = f"/api/processing/reports/{report_id}/ocr-results"

    assert client.get(endpoint).status_code == 401
    assert client.get(
        endpoint,
        headers={"Authorization": f"Bearer {citizen_token}"},
    ).status_code == 403

    empty = client.get(endpoint, headers={"Authorization": f"Bearer {admin_token}"})
    assert empty.status_code == 200
    assert empty.json() == []
    empty_status = client.get(
        f"/api/processing/reports/{report_id}/ocr-status",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert empty_status.status_code == 200
    assert empty_status.json()["jobs"] == []

    stored = client.post(
        f"/api/processing/reports/{report_id}/ocr-result",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "raw_text": "mh 13-ab 1234",
            "vehicle_number": "MH13AB1234",
            "confidence_score": 0.94,
            "needs_review": False,
            "ocr_status": "COMPLETED",
        },
    )
    assert stored.status_code == 201

    populated = client.get(
        endpoint,
        headers={"Authorization": f"Bearer {rto_token}"},
    )
    assert populated.status_code == 200
    assert populated.json()[0]["number_plate_text"] == "MH13AB1234"
    assert populated.json()[0]["raw_text"] == "mh 13-ab 1234"
    assert populated.json()[0]["confidence_score"] == 0.94
    assert populated.json()[0]["processing_status"] == "COMPLETED"


def test_ocr_result_does_not_replace_citizen_report_value(client, citizen, admin):
    _, citizen_token = citizen
    _, admin_token = admin
    report_id = _create_report(client, citizen_token)

    stored = client.post(
        f"/api/processing/reports/{report_id}/ocr-result",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "raw_text": "MH13AB1234",
            "vehicle_number": "MH13AB1234",
            "confidence_score": 0.94,
            "needs_review": True,
            "ocr_status": "COMPLETED",
        },
    )
    assert stored.status_code == 201

    report = client.get(
        f"/api/violations/{report_id}",
        headers={"Authorization": f"Bearer {citizen_token}"},
    )
    assert report.status_code == 200
    assert report.json()["vehicle_number"] == "MH12AB1234"


def test_ocr_worker_token_can_submit_result(client, citizen, monkeypatch):
    _, citizen_token = citizen
    report_id = _create_report(client, citizen_token)
    worker_token = "ocr-worker-test-token-" + "x" * 40
    monkeypatch.setattr(settings, "ai_worker_token", SecretStr(worker_token))

    response = client.post(
        f"/api/processing/reports/{report_id}/ocr-result",
        headers={"Authorization": f"Bearer {worker_token}"},
        json={
            "raw_text": "MH13AB1234",
            "vehicle_number": "MH13AB1234",
            "confidence_score": 0.94,
            "needs_review": False,
            "ocr_status": "COMPLETED",
        },
    )
    assert response.status_code == 201


def test_ocr_status_reports_queue_state_for_uploaded_image(
    client, citizen, admin, monkeypatch
):
    _, citizen_token = citizen
    _, admin_token = admin
    report_id = _create_report(client, citizen_token)
    redis_client = FakeRedis()
    monkeypatch.setattr(settings, "redis_url", "redis://test")
    monkeypatch.setattr(
        "app.services.processing_service.redis.Redis.from_url",
        lambda *_args, **_kwargs: redis_client,
    )
    upload = client.post(
        f"/api/evidence/upload/{report_id}",
        headers={"Authorization": f"Bearer {citizen_token}"},
        files={"file": ("plate.png", b"\x89PNG\r\n\x1a\n" + b"test", "image/png")},
    )
    assert upload.status_code == 201
    assert upload.json()["ai_job_status"] == "QUEUED"
    assert upload.json()["ocr_job_status"] == "QUEUED"

    ai_status_response = client.get(
        f"/api/processing/reports/{report_id}/ai-status",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert ai_status_response.status_code == 200
    assert ai_status_response.json()["jobs"][0]["status"] == "QUEUED"

    status_response = client.get(
        f"/api/processing/reports/{report_id}/ocr-status",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert status_response.status_code == 200
    assert status_response.json()["jobs"][0]["evidence_id"] == upload.json()["id"]
    assert status_response.json()["jobs"][0]["status"] == "QUEUED"


def test_ocr_status_rejects_unauthorized_and_unknown_reports(client, citizen, admin):
    _, citizen_token = citizen
    _, admin_token = admin

    denied = client.get(
        "/api/processing/reports/99999/ocr-status",
        headers={"Authorization": f"Bearer {citizen_token}"},
    )
    assert denied.status_code == 403

    missing = client.get(
        "/api/processing/reports/99999/ocr-status",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert missing.status_code == 404


def test_ai_status_is_report_scoped_and_admin_rto_authorized(client, citizen, admin):
    _, citizen_token = citizen
    _, admin_token = admin
    report_id = _create_report(client, citizen_token)
    endpoint = f"/api/processing/reports/{report_id}/ai-status"

    assert client.get(endpoint).status_code == 401
    denied = client.get(endpoint, headers={"Authorization": f"Bearer {citizen_token}"})
    assert denied.status_code == 403
    empty = client.get(endpoint, headers={"Authorization": f"Bearer {admin_token}"})
    assert empty.status_code == 200
    assert empty.json()["jobs"] == []


def test_ai_and_ocr_status_return_503_when_redis_is_unavailable(
    client, citizen, admin, monkeypatch
):
    _, citizen_token = citizen
    _, admin_token = admin
    report_id = _create_report(client, citizen_token)

    class UnavailableRedis:
        def ping(self):
            raise redis.ConnectionError("Redis is unavailable")

    monkeypatch.setattr(settings, "redis_url", "redis://unavailable")
    monkeypatch.setattr(
        "app.services.processing_service.redis.Redis.from_url",
        lambda *_args, **_kwargs: UnavailableRedis(),
    )
    upload = client.post(
        f"/api/evidence/upload/{report_id}",
        headers={"Authorization": f"Bearer {citizen_token}"},
        files={"file": ("traffic.png", b"\x89PNG\r\n\x1a\n" + b"test", "image/png")},
    )
    assert upload.status_code == 201

    for processor, detail in (
        ("ai", "AI processing status is unavailable"),
        ("ocr", "OCR processing status is unavailable"),
    ):
        response = client.get(
            f"/api/processing/reports/{report_id}/{processor}-status",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert response.status_code == 503
        assert response.json()["detail"] == detail


def test_ocr_queue_deduplicates_for_the_same_evidence(monkeypatch):
    redis_client = FakeRedis()
    monkeypatch.setattr(settings, "redis_url", "redis://test")
    monkeypatch.setattr(
        "app.services.processing_service.redis.Redis.from_url",
        lambda *_args, **_kwargs: redis_client,
    )

    first = enqueue_ocr_job(1, 42)
    second = enqueue_ocr_job(1, 42)
    assert first == second
    assert len(redis_client.lists["ocr:jobs"]) == 1
