from __future__ import annotations

import json
import logging
import math
import os
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping
from uuid import UUID, uuid4

import httpx
import redis
from dotenv import load_dotenv

from traffic_ai.inference.yolo_detector import YOLODetector

logger = logging.getLogger("traffic_ai.worker")

_RENEW_LOCK_SCRIPT = """
-- AI_WORKER_RENEW
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('EXPIRE', KEYS[1], ARGV[2])
end
return 0
"""
_RELEASE_LOCK_SCRIPT = """
-- AI_WORKER_RELEASE
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
"""
_REQUEUE_JOB_SCRIPT = """
-- Move an in-flight job back to the queue atomically.
redis.call('LREM', KEYS[1], 1, ARGV[1])
redis.call('RPUSH', KEYS[2], ARGV[1])
redis.call('SETEX', KEYS[3], ARGV[2], 'QUEUED')
return 1
"""
_DEAD_LETTER_JOB_SCRIPT = """
-- Retain an unreportable job atomically.
redis.call('LREM', KEYS[1], 1, ARGV[1])
redis.call('LPUSH', KEYS[2], ARGV[1])
redis.call('SETEX', KEYS[3], ARGV[2], 'DEAD_LETTER')
return 1
"""
_RECOVER_JOB_SCRIPT = """
-- Recover a job left in the processing list after a worker restart.
if redis.call('LREM', KEYS[1], 1, ARGV[1]) > 0 then
    return redis.call('LPUSH', KEYS[2], ARGV[1])
end
return 0
"""


@dataclass(frozen=True)
class WorkerSettings:
    redis_url: str
    backend_api_url: str
    worker_token: str
    model_path: Path
    confidence_threshold: float = 0.25
    max_retries: int = 3
    retry_delay_seconds: float = 2.0
    job_ttl_seconds: int = 30 * 24 * 60 * 60
    max_evidence_bytes: int = 50 * 1024 * 1024
    lock_ttl_seconds: int = 60
    queue_key: str = "ai:jobs"
    processing_key: str = "ai:jobs:processing"
    dead_letter_key: str = "ai:jobs:dead-letter"
    worker_lock_key: str = "ai:worker:lock"

    @classmethod
    def from_env(cls) -> "WorkerSettings":
        load_dotenv()
        required = ("REDIS_URL", "BACKEND_API_URL", "AI_WORKER_TOKEN", "AI_MODEL_PATH")
        missing = [name for name in required if not os.environ.get(name)]
        if missing:
            raise ValueError(f"Missing required AI worker settings: {', '.join(missing)}")

        token = os.environ["AI_WORKER_TOKEN"]
        if len(token) < 32:
            raise ValueError("AI_WORKER_TOKEN must be at least 32 characters")

        model_path = Path(os.environ["AI_MODEL_PATH"]).expanduser().resolve()
        if model_path.suffix.lower() not in {".pt", ".onnx"}:
            raise ValueError("AI_MODEL_PATH must point to a .pt or .onnx model")
        if not model_path.is_file():
            raise FileNotFoundError("Configured AI_MODEL_PATH does not exist")

        confidence_threshold = float(os.getenv("AI_CONFIDENCE_THRESHOLD", "0.25"))
        max_retries = int(os.getenv("AI_MAX_RETRIES", "3"))
        retry_delay = float(os.getenv("AI_RETRY_DELAY_SECONDS", "2"))
        max_evidence_bytes = int(os.getenv("AI_MAX_EVIDENCE_BYTES", str(50 * 1024 * 1024)))
        if not 0 <= confidence_threshold <= 1:
            raise ValueError("AI_CONFIDENCE_THRESHOLD must be between 0 and 1")
        if max_retries < 1:
            raise ValueError("AI_MAX_RETRIES must be at least 1")
        if retry_delay < 0 or max_evidence_bytes < 1:
            raise ValueError("AI retry delay and image size limit must be positive")

        return cls(
            redis_url=os.environ["REDIS_URL"],
            backend_api_url=os.environ["BACKEND_API_URL"].rstrip("/"),
            worker_token=token,
            model_path=model_path,
            confidence_threshold=confidence_threshold,
            max_retries=max_retries,
            retry_delay_seconds=retry_delay,
            max_evidence_bytes=max_evidence_bytes,
        )


@dataclass(frozen=True)
class AIJob:
    report_id: int
    job_id: str
    evidence_id: int

    @classmethod
    def parse(cls, payload: str | bytes) -> "AIJob":
        if isinstance(payload, bytes):
            payload = payload.decode("utf-8")
        data = json.loads(payload)
        report_id = int(data["report_id"])
        evidence_id = int(data["evidence_id"])
        job_id = str(UUID(str(data["job_id"])))
        if report_id < 1 or evidence_id < 1:
            raise ValueError("AI job identifiers must be positive")
        return cls(report_id=report_id, job_id=job_id, evidence_id=evidence_id)


def load_detector(settings: WorkerSettings) -> YOLODetector:
    return YOLODetector.from_settings(
        settings.model_path,
        settings.confidence_threshold,
    )


class AIWorker:
    def __init__(
        self,
        settings: WorkerSettings,
        redis_client: Any,
        detector: Any,
        backend_client: Any,
        *,
        sleep: Any = time.sleep,
    ) -> None:
        self.settings = settings
        self.redis = redis_client
        self.detector = detector
        self.backend = backend_client
        self.sleep = sleep
        self.owner = uuid4().hex
        self._stop_heartbeat = threading.Event()
        self._lock_lost = threading.Event()
        self._heartbeat_thread: threading.Thread | None = None
        self._started = False

    def start(self) -> None:
        self.redis.ping()
        acquired = self.redis.set(
            self.settings.worker_lock_key,
            self.owner,
            nx=True,
            ex=self.settings.lock_ttl_seconds,
        )
        if not acquired:
            raise RuntimeError("Another AI worker process already owns the queue")

        self._recover_processing_jobs()
        self._stop_heartbeat.clear()
        self._heartbeat_thread = threading.Thread(
            target=self._renew_lock,
            name="ai-worker-lock-renewal",
            daemon=True,
        )
        self._heartbeat_thread.start()
        self._started = True

    def stop(self) -> None:
        if not self._started:
            return
        self._stop_heartbeat.set()
        if self._heartbeat_thread is not None:
            self._heartbeat_thread.join(timeout=2)
        try:
            self.redis.eval(
                _RELEASE_LOCK_SCRIPT,
                1,
                self.settings.worker_lock_key,
                self.owner,
            )
        except redis.RedisError:
            logger.error("Could not release the AI worker queue lock")
        self._started = False

    def run_forever(self) -> None:
        self.start()
        try:
            while not self._stop_heartbeat.is_set():
                self.process_one()
        finally:
            self.stop()

    def process_one(self) -> bool:
        if not self._started:
            self.start()
        if self._lock_lost.is_set():
            raise RuntimeError("AI worker queue lock was lost")

        raw_job = self.redis.brpoplpush(
            self.settings.queue_key,
            self.settings.processing_key,
            timeout=1,
        )
        if raw_job is None:
            return False

        try:
            job = AIJob.parse(raw_job)
        except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError, ValueError):
            self.redis.lrem(self.settings.processing_key, 1, raw_job)
            self.redis.lpush(self.settings.dead_letter_key, raw_job)
            logger.error("Moved malformed AI job to the dead-letter queue")
            return True

        status_key = f"ai:job:{job.job_id}"
        if self.redis.get(status_key) == "COMPLETED":
            self.redis.lrem(self.settings.processing_key, 1, raw_job)
            return True

        attempt_key = f"ai:attempts:{job.job_id}"
        attempt = int(self.redis.incr(attempt_key))
        self.redis.expire(attempt_key, self.settings.job_ttl_seconds)
        self.redis.setex(status_key, self.settings.job_ttl_seconds, "PROCESSING")

        try:
            payload = self._run_inference(job)
            self._post_result(job.report_id, payload)
            self.redis.setex(status_key, self.settings.job_ttl_seconds, "COMPLETED")
            self.redis.delete(attempt_key)
            self.redis.lrem(self.settings.processing_key, 1, raw_job)
        except Exception as error:
            logger.warning(
                "AI job %s failed on attempt %s (%s)",
                job.job_id,
                attempt,
                type(error).__name__,
            )
            self._handle_failure(job, raw_job, status_key, attempt)
        return True

    def _run_inference(self, job: AIJob) -> dict[str, Any]:
        response = self.backend.get(
            f"{self.settings.backend_api_url}/api/processing/worker/"
            f"reports/{job.report_id}/evidence/{job.evidence_id}"
        )
        response.raise_for_status()
        content_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
        suffix = {
            "image/jpeg": ".jpg",
            "image/png": ".png",
            "video/mp4": ".mp4",
            "video/x-msvideo": ".avi",
            "video/quicktime": ".mov",
        }.get(content_type)
        if suffix is None:
            raise ValueError("Backend returned an unsupported evidence type")
        content = response.content
        if not content or len(content) > self.settings.max_evidence_bytes:
            raise ValueError("Backend returned an invalid evidence image")

        with tempfile.TemporaryDirectory() as temporary_directory:
            image_path = Path(temporary_directory) / f"evidence{suffix}"
            image_path.write_bytes(content)
            raw_detections = self.detector.predict(str(image_path))

        detections = [self._validate_detection(item) for item in raw_detections]
        if not detections:
            return {
                "job_id": job.job_id,
                "detected_violation": "UNKNOWN",
                "confidence_score": 0.0,
                "bbox": None,
                "detections": [],
                "needs_review": True,
                "processing_status": "NEEDS_REVIEW",
                "model_version": self.settings.model_path.name,
            }

        primary = max(detections, key=lambda detection: detection["confidence"])
        needs_review = any(detection["needs_review"] for detection in detections)
        return {
            "job_id": job.job_id,
            "detected_violation": primary["violation"],
            "confidence_score": primary["confidence"],
            "bbox": primary["bbox"],
            "detections": detections,
            "needs_review": needs_review,
            "processing_status": "NEEDS_REVIEW" if needs_review else "COMPLETED",
            "model_version": self.settings.model_path.name,
        }

    @staticmethod
    def _validate_detection(value: Any) -> dict[str, Any]:
        if isinstance(value, Mapping):
            violation = value.get("violation")
            confidence = value.get("confidence")
            bbox = value.get("bbox")
            needs_review = value.get("needs_review")
            human_review = value.get("human_review", False)
        else:
            violation = getattr(value, "violation", None)
            confidence = getattr(value, "confidence", None)
            bbox = getattr(value, "bbox", None)
            needs_review = getattr(value, "needs_review", None)
            human_review = getattr(value, "human_review", False)

        if not isinstance(violation, str) or not violation.strip():
            raise ValueError("Detection is missing its violation class")
        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
            or not math.isfinite(confidence)
            or not 0 <= confidence <= 1
        ):
            raise ValueError("Detection confidence must be finite and between 0 and 1")
        if (
            not isinstance(bbox, (list, tuple))
            or len(bbox) != 4
            or any(
                isinstance(coordinate, bool)
                or not isinstance(coordinate, (int, float))
                or not math.isfinite(coordinate)
                for coordinate in bbox
            )
        ):
            raise ValueError("Detection bounding box must contain four finite values")
        if not isinstance(needs_review, bool):
            raise ValueError("Detection needs_review must be a boolean")
        if not isinstance(human_review, bool):
            raise ValueError("Detection human_review must be a boolean")
        return {
            "violation": violation,
            "confidence": float(confidence),
            "bbox": [float(coordinate) for coordinate in bbox],
            "needs_review": needs_review,
            "human_review": human_review,
        }

    def _post_result(self, report_id: int, payload: dict[str, Any]) -> None:
        response = self.backend.post(
            f"{self.settings.backend_api_url}/api/processing/"
            f"reports/{report_id}/ai-result",
            json=payload,
        )
        response.raise_for_status()

    def _handle_failure(
        self,
        job: AIJob,
        raw_job: str | bytes,
        status_key: str,
        attempt: int,
    ) -> None:
        if attempt < self.settings.max_retries:
            self.redis.eval(
                _REQUEUE_JOB_SCRIPT,
                3,
                self.settings.processing_key,
                self.settings.queue_key,
                status_key,
                raw_job,
                self.settings.job_ttl_seconds,
            )
            if self.settings.retry_delay_seconds:
                self.sleep(self.settings.retry_delay_seconds)
            return

        failure_result = {
            "job_id": job.job_id,
            "detected_violation": "UNKNOWN",
            "confidence_score": 0.0,
            "bbox": None,
            "detections": [],
            "needs_review": True,
            "processing_status": "FAILED",
            "model_version": self.settings.model_path.name,
        }
        try:
            self._post_result(job.report_id, failure_result)
        except Exception as error:
            self.redis.eval(
                _DEAD_LETTER_JOB_SCRIPT,
                3,
                self.settings.processing_key,
                self.settings.dead_letter_key,
                status_key,
                raw_job,
                self.settings.job_ttl_seconds,
            )
            logger.error(
                "AI job %s could not report final failure (%s); retained for recovery",
                job.job_id,
                type(error).__name__,
            )
            return

        self.redis.setex(status_key, self.settings.job_ttl_seconds, "FAILED")
        self.redis.lrem(self.settings.processing_key, 1, raw_job)

    def _recover_processing_jobs(self) -> None:
        pending = self.redis.lrange(self.settings.processing_key, 0, -1)
        for raw_job in pending:
            self.redis.eval(
                _RECOVER_JOB_SCRIPT,
                2,
                self.settings.processing_key,
                self.settings.queue_key,
                raw_job,
            )

    def _renew_lock(self) -> None:
        while not self._stop_heartbeat.wait(self.settings.lock_ttl_seconds / 3):
            try:
                renewed = self.redis.eval(
                    _RENEW_LOCK_SCRIPT,
                    1,
                    self.settings.worker_lock_key,
                    self.owner,
                    self.settings.lock_ttl_seconds,
                )
            except redis.RedisError:
                renewed = 0
            if not renewed:
                self._lock_lost.set()
                logger.error("AI worker queue lock renewal failed")
                return


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        settings = WorkerSettings.from_env()
        try:
            detector = load_detector(settings)
        except Exception as error:
            logger.error("Could not load the configured YOLO model (%s)", type(error).__name__)
            return 1
        redis_client = redis.Redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
        )
        headers = {"Authorization": f"Bearer {settings.worker_token}"}
        with httpx.Client(headers=headers, timeout=30) as backend_client:
            AIWorker(settings, redis_client, detector, backend_client).run_forever()
    except KeyboardInterrupt:
        return 0
    except (OSError, RuntimeError, ValueError, redis.RedisError) as error:
        logger.error("AI worker startup or service failure (%s)", type(error).__name__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
