from __future__ import annotations

import json
import sys
import types
from pathlib import Path
from uuid import uuid4

import httpx
import pytest

from fake_redis import FakeRedis
from traffic_ai.inference.yolo_detector import YOLODetector
from traffic_ai.schemas.detection_result import DetectionResult
from traffic_ai.worker import AIWorker, WorkerSettings, load_detector


class FakeBackend:
    def __init__(
        self,
        *,
        content: bytes = b"\x89PNG\r\n\x1a\nimage",
        content_type: str = "image/png",
        get_error: Exception | None = None,
        post_error: Exception | None = None,
    ) -> None:
        self.content = content
        self.content_type = content_type
        self.get_error = get_error
        self.post_error = post_error
        self.get_urls: list[str] = []
        self.posts: list[tuple[str, dict]] = []

    def get(self, url: str) -> httpx.Response:
        self.get_urls.append(url)
        if self.get_error is not None:
            raise self.get_error
        return httpx.Response(
            200,
            headers={"content-type": self.content_type},
            content=self.content,
            request=httpx.Request("GET", url),
        )

    def post(self, url: str, *, json: dict) -> httpx.Response:
        self.posts.append((url, json))
        if self.post_error is not None:
            raise self.post_error
        return httpx.Response(
            201,
            json={"status": "stored"},
            request=httpx.Request("POST", url),
        )


class FakeDetector:
    def __init__(self, detections: list[DetectionResult] | None = None) -> None:
        self.detections = detections or []
        self.paths: list[str] = []

    def predict(self, image_path: str) -> list[DetectionResult]:
        self.paths.append(image_path)
        assert Path(image_path).is_file()
        return self.detections


def _settings(tmp_path: Path, **changes) -> WorkerSettings:
    model_path = tmp_path / "best.pt"
    model_path.write_bytes(b"configured model placeholder")
    values = {
        "redis_url": "redis://test",
        "backend_api_url": "http://backend.test",
        "worker_token": "t" * 48,
        "model_path": model_path,
        "retry_delay_seconds": 0,
    }
    values.update(changes)
    return WorkerSettings(**values)


def _enqueue(redis_client: FakeRedis, report_id: int = 7, evidence_id: int = 11) -> str:
    job_id = str(uuid4())
    redis_client.rpush(
        "ai:jobs",
        json.dumps(
            {
                "report_id": report_id,
                "evidence_id": evidence_id,
                "job_id": job_id,
            }
        ),
    )
    return job_id


def test_worker_loads_configured_model_once_and_reuses_detector(tmp_path, monkeypatch):
    settings = _settings(tmp_path)
    model_loads = []

    class FakeYOLO:
        def __init__(self, path):
            model_loads.append(path)

    monkeypatch.setitem(
        sys.modules,
        "ultralytics",
        types.SimpleNamespace(YOLO=FakeYOLO),
    )
    detector = load_detector(settings)

    assert isinstance(detector, YOLODetector)
    assert model_loads == [str(settings.model_path)]


def test_worker_consumes_job_downloads_evidence_and_posts_detection_json(tmp_path):
    redis_client = FakeRedis()
    job_id = _enqueue(redis_client, report_id=3, evidence_id=9)
    backend = FakeBackend()
    detector = FakeDetector(
        [
            DetectionResult("No Helmet", 0.94, [1, 2, 30, 40], False),
            DetectionResult("Mobile Phone", 0.63, [5, 6, 20, 25], True),
        ]
    )
    worker = AIWorker(
        _settings(tmp_path),
        redis_client,
        detector,
        backend,
        sleep=lambda _delay: None,
    )

    assert worker.process_one() is True
    result = backend.posts[0][1]
    assert backend.get_urls == [
        "http://backend.test/api/processing/worker/reports/3/evidence/9"
    ]
    assert result["job_id"] == job_id
    assert result["detected_violation"] == "No Helmet"
    assert result["confidence_score"] == 0.94
    assert result["needs_review"] is True
    assert result["processing_status"] == "NEEDS_REVIEW"
    assert len(result["detections"]) == 2
    assert redis_client.get(f"ai:job:{job_id}") == "COMPLETED"
    assert not redis_client.lists["ai:jobs:processing"]
    worker.stop()


def test_worker_marks_empty_detection_as_needs_review(tmp_path):
    redis_client = FakeRedis()
    _enqueue(redis_client)
    backend = FakeBackend()
    worker = AIWorker(
        _settings(tmp_path),
        redis_client,
        FakeDetector(),
        backend,
        sleep=lambda _delay: None,
    )

    worker.process_one()

    result = backend.posts[0][1]
    assert result["detected_violation"] == "UNKNOWN"
    assert result["processing_status"] == "NEEDS_REVIEW"
    assert result["needs_review"] is True
    worker.stop()


def test_worker_retries_backend_failure_then_reports_failed_job(tmp_path):
    redis_client = FakeRedis()
    job_id = _enqueue(redis_client)
    backend = FakeBackend(get_error=httpx.ConnectError("unavailable"))
    worker = AIWorker(
        _settings(tmp_path, max_retries=2),
        redis_client,
        FakeDetector(),
        backend,
        sleep=lambda _delay: None,
    )

    worker.process_one()
    assert redis_client.get(f"ai:job:{job_id}") == "QUEUED"
    assert len(redis_client.lists["ai:jobs"]) == 1

    worker.process_one()
    assert backend.posts[0][1]["processing_status"] == "FAILED"
    assert redis_client.get(f"ai:job:{job_id}") == "FAILED"
    assert not redis_client.lists["ai:jobs"]
    worker.stop()


def test_worker_retains_job_if_final_backend_update_fails(tmp_path):
    redis_client = FakeRedis()
    job_id = _enqueue(redis_client)
    backend = FakeBackend(post_error=httpx.ConnectError("unavailable"))
    worker = AIWorker(
        _settings(tmp_path, max_retries=1),
        redis_client,
        FakeDetector([DetectionResult("No Helmet", 0.9, [1, 2, 3, 4], False)]),
        backend,
        sleep=lambda _delay: None,
    )

    worker.process_one()

    assert redis_client.get(f"ai:job:{job_id}") == "DEAD_LETTER"
    assert len(redis_client.lists["ai:jobs:dead-letter"]) == 1
    worker.stop()


def test_worker_recovers_in_flight_job_after_restart(tmp_path):
    redis_client = FakeRedis()
    job_id = _enqueue(redis_client)
    raw_job = redis_client.lists["ai:jobs"].pop()
    redis_client.lpush("ai:jobs:processing", raw_job)
    worker = AIWorker(
        _settings(tmp_path),
        redis_client,
        FakeDetector(),
        FakeBackend(),
    )

    worker.start()

    assert redis_client.lists["ai:jobs"] == [raw_job]
    assert not redis_client.lists["ai:jobs:processing"]
    assert job_id in raw_job
    worker.stop()


def test_worker_rejects_invalid_detection_payload(tmp_path):
    redis_client = FakeRedis()
    job_id = _enqueue(redis_client)
    backend = FakeBackend()
    worker = AIWorker(
        _settings(tmp_path, max_retries=1),
        redis_client,
        FakeDetector([DetectionResult("No Helmet", 1.2, [1, 2, 3, 4], False)]),
        backend,
        sleep=lambda _delay: None,
    )

    worker.process_one()

    assert backend.posts[0][1]["processing_status"] == "FAILED"
    assert redis_client.get(f"ai:job:{job_id}") == "FAILED"
    worker.stop()


def test_worker_config_requires_an_existing_explicit_model(tmp_path, monkeypatch):
    monkeypatch.setenv("REDIS_URL", "redis://test")
    monkeypatch.setenv("BACKEND_API_URL", "http://backend.test")
    monkeypatch.setenv("AI_WORKER_TOKEN", "t" * 48)
    monkeypatch.setenv("AI_MODEL_PATH", str(tmp_path / "missing.pt"))

    with pytest.raises(FileNotFoundError, match="AI_MODEL_PATH"):
        WorkerSettings.from_env()
