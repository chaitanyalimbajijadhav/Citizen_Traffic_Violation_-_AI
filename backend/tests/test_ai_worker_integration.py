from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import SecretStr

AI_SERVICE_ROOT = Path(__file__).resolve().parents[2] / "ai-service"
sys.path.insert(0, str(AI_SERVICE_ROOT))
sys.path.insert(0, str(AI_SERVICE_ROOT / "tests"))

from fake_redis import FakeRedis
from traffic_ai.schemas.detection_result import DetectionResult
from traffic_ai.worker import AIWorker, WorkerSettings

from app.core.config import settings
from app.models.result import AIResult

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24
WORKER_TOKEN = "worker-test-token-" + "x" * 40


class BackendClientAdapter:
    def __init__(self, client, token: str) -> None:
        self.client = client
        self.headers = {"Authorization": f"Bearer {token}"}
        self.posts: list[dict] = []

    def get(self, url: str):
        return self.client.get(urlsplit(url).path, headers=self.headers)

    def post(self, url: str, *, json: dict):
        self.posts.append(json)
        return self.client.post(urlsplit(url).path, headers=self.headers, json=json)


class FakeDetector:
    def __init__(self) -> None:
        self.paths: list[str] = []

    def predict(self, image_path: str) -> list[DetectionResult]:
        self.paths.append(image_path)
        assert Path(image_path).read_bytes() == PNG_BYTES
        return [DetectionResult("No Helmet", 0.93, [10, 20, 100, 120], False)]


def _create_report(client, token: str) -> int:
    response = client.post(
        "/api/violations",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "violation_type": "no_helmet",
            "latitude": 19.0,
            "longitude": 72.0,
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_backend_worker_backend_flow_and_job_idempotency(
    client, citizen, admin, db_factory, monkeypatch, tmp_path
):
    _, citizen_token = citizen
    _, admin_token = admin
    report_id = _create_report(client, citizen_token)
    redis_client = FakeRedis()
    monkeypatch.setattr(settings, "redis_url", "redis://test")
    monkeypatch.setattr(settings, "ai_worker_token", SecretStr(WORKER_TOKEN))
    monkeypatch.setattr(
        "app.services.processing_service.redis.Redis.from_url",
        lambda *_args, **_kwargs: redis_client,
    )

    upload = client.post(
        f"/api/evidence/upload/{report_id}",
        headers={"Authorization": f"Bearer {citizen_token}"},
        files={"file": ("helmet.png", PNG_BYTES, "image/png")},
    )
    assert upload.status_code == 201
    uploaded = upload.json()
    assert uploaded["ai_job_status"] == "QUEUED"
    assert uploaded["ai_job_id"]

    model_path = tmp_path / "best.pt"
    model_path.write_bytes(b"test model placeholder")
    detector = FakeDetector()
    backend_client = BackendClientAdapter(client, WORKER_TOKEN)
    worker = AIWorker(
        WorkerSettings(
            redis_url="redis://test",
            backend_api_url="http://testserver",
            worker_token=WORKER_TOKEN,
            model_path=model_path,
            retry_delay_seconds=0,
        ),
        redis_client,
        detector,
        backend_client,
        sleep=lambda _delay: None,
    )

    assert worker.process_one() is True
    worker.stop()
    assert len(detector.paths) == 1

    with db_factory() as db:
        result = db.query(AIResult).filter(AIResult.report_id == report_id).one()
        assert result.job_id == uploaded["ai_job_id"]
        assert result.detected_class == "No Helmet"
        assert result.processing_status == "COMPLETED"
        assert result.detections_json is not None

    admin_results = client.get(
        f"/api/processing/reports/{report_id}/ai-results",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_results.status_code == 200
    assert admin_results.json()[0]["detected_violation"] == "No Helmet"

    result_payload = backend_client.posts[0]
    duplicate = client.post(
        f"/api/processing/reports/{report_id}/ai-result",
        headers={"Authorization": f"Bearer {WORKER_TOKEN}"},
        json=result_payload,
    )
    assert duplicate.status_code == 200

    with db_factory() as db:
        assert db.query(AIResult).filter(AIResult.report_id == report_id).count() == 1

    denied = client.get(
        f"/api/processing/reports/{report_id}/ai-results",
        headers={"Authorization": f"Bearer {citizen_token}"},
    )
    assert denied.status_code == 403
