import json
import logging
from uuid import uuid4

from fastapi import HTTPException, status
import redis
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.evidence import Evidence
from app.models.report import Report
from app.models.result import AIResult, OCRResult
from app.schemas.processing import AIResultRequest, OCRResultRequest

logger = logging.getLogger(__name__)

_AI_JOB_TTL_SECONDS = 30 * 24 * 60 * 60
_OCR_JOB_TTL_SECONDS = 30 * 24 * 60 * 60
_ENQUEUE_AI_JOB_SCRIPT = """
local existing = redis.call('GET', KEYS[1])
if existing then
    return {existing, 0}
end
redis.call('SET', KEYS[1], ARGV[1], 'EX', ARGV[3])
redis.call('RPUSH', KEYS[2], ARGV[2])
redis.call('SETEX', KEYS[3], ARGV[3], 'QUEUED')
return {ARGV[1], 1}
"""
_ENQUEUE_OCR_JOB_SCRIPT = """
local existing = redis.call('GET', KEYS[1])
if existing then
    return {existing, 0}
end
redis.call('SET', KEYS[1], ARGV[1], 'EX', ARGV[3])
redis.call('RPUSH', KEYS[2], ARGV[2])
redis.call('SETEX', KEYS[3], ARGV[3], 'QUEUED')
return {ARGV[1], 1}
"""


def enqueue_ai_job(report_id: int, evidence_id: int) -> str:
    if not settings.redis_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI processing queue is not configured",
        )
    try:
        client = redis.Redis.from_url(settings.redis_url, decode_responses=True)
        client.ping()
        job_id = str(uuid4())
        payload = json.dumps(
            {
                "job_id": job_id,
                "report_id": report_id,
                "evidence_id": evidence_id,
            },
            separators=(",", ":"),
        )
        result = client.eval(
            _ENQUEUE_AI_JOB_SCRIPT,
            3,
            f"ai:job:for-evidence:{evidence_id}",
            "ai:jobs",
            f"ai:job:{job_id}",
            job_id,
            payload,
            _AI_JOB_TTL_SECONDS,
        )
        if not isinstance(result, (list, tuple)) or not result:
            raise redis.RedisError("AI queue returned an invalid enqueue result")
        queued_job_id = result[0]
        return queued_job_id.decode() if isinstance(queued_job_id, bytes) else queued_job_id
    except (redis.RedisError, OSError, ValueError) as error:
        logger.error(
            "Unable to enqueue AI job for report %s (%s)",
            report_id,
            type(error).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI processing queue is unavailable",
        ) from error


def enqueue_ocr_job(report_id: int, evidence_id: int) -> str:
    if not settings.redis_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OCR processing queue is not configured",
        )
    try:
        client = redis.Redis.from_url(settings.redis_url, decode_responses=True)
        client.ping()
        job_id = str(uuid4())
        payload = json.dumps(
            {
                "job_id": job_id,
                "report_id": report_id,
                "evidence_id": evidence_id,
            },
            separators=(",", ":"),
        )
        result = client.eval(
            _ENQUEUE_OCR_JOB_SCRIPT,
            3,
            f"ocr:job:for-evidence:{evidence_id}",
            "ocr:jobs",
            f"ocr:job:{job_id}",
            job_id,
            payload,
            _OCR_JOB_TTL_SECONDS,
        )
        if not isinstance(result, (list, tuple)) or not result:
            raise redis.RedisError("OCR queue returned an invalid enqueue result")
        queued_job_id = result[0]
        return queued_job_id.decode() if isinstance(queued_job_id, bytes) else queued_job_id
    except (redis.RedisError, OSError, ValueError) as error:
        logger.error(
            "Unable to enqueue OCR job for report %s (%s)",
            report_id,
            type(error).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OCR processing queue is unavailable",
        ) from error


def _get_report_job_statuses(
    db: Session,
    report_id: int,
    processor: str,
) -> list[dict[str, int | str | None]]:
    evidence = (
        db.query(Evidence)
        .filter(
            Evidence.report_id == report_id,
            Evidence.file_type.in_(("image/jpeg", "image/png")),
        )
        .order_by(Evidence.created_at, Evidence.id)
        .all()
    )
    if not evidence:
        return []
    if not settings.redis_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"{processor.upper()} processing queue is not configured",
        )

    try:
        client = redis.Redis.from_url(settings.redis_url, decode_responses=True)
        client.ping()
        statuses = []
        for item in evidence:
            job_id = client.get(f"{processor}:job:for-evidence:{item.id}")
            status_value = client.get(f"{processor}:job:{job_id}") if job_id else None
            statuses.append(
                {
                    "evidence_id": item.id,
                    "job_id": job_id,
                    "status": status_value or "NOT_QUEUED",
                }
            )
        return statuses
    except (redis.RedisError, OSError, ValueError) as error:
        logger.error(
            "Unable to read %s job status for report %s (%s)",
            processor.upper(),
            report_id,
            type(error).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"{processor.upper()} processing status is unavailable",
        ) from error


def get_ai_job_statuses(
    db: Session, report_id: int
) -> list[dict[str, int | str | None]]:
    return _get_report_job_statuses(db, report_id, "ai")


def get_ocr_job_statuses(
    db: Session, report_id: int
) -> list[dict[str, int | str | None]]:
    return _get_report_job_statuses(db, report_id, "ocr")


def save_ai_result(
    db: Session, report: Report, request: AIResultRequest
) -> tuple[AIResult, bool]:
    bbox_json = json.dumps(request.bbox) if request.bbox is not None else None
    detections_json = json.dumps(
        [detection.model_dump(mode="json") for detection in request.detections],
        sort_keys=True,
        separators=(",", ":"),
    )
    job_id = str(request.job_id) if request.job_id is not None else None

    if job_id is not None:
        existing = db.query(AIResult).filter(AIResult.job_id == job_id).one_or_none()
        if existing is not None:
            same_result = (
                existing.report_id == report.id
                and existing.model_version == request.model_version
                and existing.detected_class == request.detected_violation
                and existing.confidence == request.confidence_score
                and existing.bbox_json == bbox_json
                and existing.detections_json == detections_json
                and existing.needs_review == str(request.needs_review).lower()
                and existing.processing_status == request.processing_status
            )
            if not same_result:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="AI job id was already stored with different results",
                )
            return existing, False

    result = AIResult(
        report_id=report.id,
        job_id=job_id,
        model_version=request.model_version,
        detected_class=request.detected_violation,
        confidence=request.confidence_score,
        bbox_json=bbox_json,
        detections_json=detections_json,
        needs_review=str(request.needs_review).lower(),
        processing_status=request.processing_status,
    )
    db.add(result)
    if request.vehicle_number:
        report.vehicle_number = request.vehicle_number.strip().upper()
    return result, True


def save_ocr_result(db: Session, report: Report, request: OCRResultRequest) -> OCRResult:
    result = OCRResult(
        report_id=report.id,
        raw_text=request.raw_text,
        normalized_text=request.vehicle_number,
        confidence=request.confidence_score,
        engine_version=request.engine_version,
        needs_review=str(request.needs_review).lower(),
        status="NEEDS_REVIEW" if request.needs_review else request.ocr_status,
    )
    db.add(result)
    return result
