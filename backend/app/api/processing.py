import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    get_current_user,
    require_ai_worker,
    require_ai_worker_or_roles,
    require_roles,
)
from app.db.database import get_db
from app.models.evidence import Evidence
from app.models.report import Report
from app.models.result import AIResult, OCRResult
from app.models.user import User
from app.schemas.processing import (
    AIResultResponse,
    AIResultRequest,
    AIJobStatusResponse,
    OCRJobStatusResponse,
    OCRResultResponse,
    OCRResultRequest,
    ProcessingStatusResponse,
    RuleEvaluationResponse,
)
from app.services.audit_service import add_audit_log
from app.services.processing_service import (
    enqueue_ai_job,
    get_ai_job_statuses,
    get_ocr_job_statuses,
    save_ai_result,
    save_ocr_result,
)
from app.services.rule_service import evaluate_report_ai_results
from app.services.violation_service import (
    get_report_for_user,
    transition_report_status,
)

router = APIRouter()


@router.post(
    "/reports/{report_id}/ai-job",
    response_model=ProcessingStatusResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def create_ai_job(
    report_id: int,
    evidence_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "RTO")),
):
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    if report.report_status not in {"SUBMITTED", "AI_PROCESSING"}:
        raise HTTPException(
            status_code=409,
            detail="AI processing can only be queued for a submitted report",
        )

    evidence_query = db.query(Evidence).filter(
        Evidence.report_id == report_id,
        Evidence.file_type.in_(("image/jpeg", "image/png")),
    )
    if evidence_id is not None:
        evidence_query = evidence_query.filter(Evidence.id == evidence_id)
    else:
        evidence_query = evidence_query.order_by(Evidence.created_at.desc())
    evidence = evidence_query.first()
    if evidence is None:
        raise HTTPException(status_code=404, detail="Image evidence not found")

    job_id = enqueue_ai_job(report_id, evidence.id)
    if report.report_status == "SUBMITTED":
        transition_report_status(
            db, report, "AI_PROCESSING", current_user.id, "AI processing queued"
        )
    db.commit()
    return {"report_id": report_id, "job_id": job_id, "status": "AI_PROCESSING"}


@router.get(
    "/reports/{report_id}/status",
    response_model=ProcessingStatusResponse,
)
def processing_status(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = get_report_for_user(db, report_id, current_user)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return {"report_id": report_id, "job_id": None, "status": report.report_status}


@router.post("/reports/{report_id}/ai-result", status_code=status.HTTP_201_CREATED)
def receive_ai_result(
    report_id: int,
    request: AIResultRequest,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(require_ai_worker_or_roles),
):
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    if current_user is None and request.job_id is None:
        raise HTTPException(
            status_code=422,
            detail="AI worker results must include a job id",
        )
    result, created = save_ai_result(db, report, request)
    if created:
        add_audit_log(
            db,
            current_user.id if current_user is not None else None,
            "AI_RESULT",
            "report",
            report_id,
        )
    db.commit()
    db.refresh(result)
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return {"status": "stored", "result_id": result.id}


@router.get(
    "/reports/{report_id}/ai-results",
    response_model=list[AIResultResponse],
)
def list_ai_results(
    report_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("ADMIN", "RTO")),
):
    if db.get(Report, report_id) is None:
        raise HTTPException(status_code=404, detail="Report not found")
    results = (
        db.query(AIResult)
        .filter(AIResult.report_id == report_id)
        .order_by(AIResult.id)
        .all()
    )
    return [
        {
            "id": result.id,
            "report_id": result.report_id,
            "job_id": result.job_id,
            "detected_violation": result.detected_class,
            "confidence_score": result.confidence,
            "bbox": json.loads(result.bbox_json) if result.bbox_json else None,
            "detections": json.loads(result.detections_json)
            if result.detections_json
            else [],
            "needs_review": result.needs_review == "true",
            "processing_status": result.processing_status,
            "model_version": result.model_version,
        }
        for result in results
    ]


@router.get(
    "/reports/{report_id}/ai-status",
    response_model=AIJobStatusResponse,
)
def ai_job_status(
    report_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("ADMIN", "RTO")),
):
    if db.get(Report, report_id) is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return {
        "report_id": report_id,
        "jobs": get_ai_job_statuses(db, report_id),
    }


@router.get(
    "/reports/{report_id}/rule-results",
    response_model=list[RuleEvaluationResponse],
)
def list_rule_results(
    report_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("ADMIN", "RTO")),
):
    if db.get(Report, report_id) is None:
        raise HTTPException(status_code=404, detail="Report not found")
    results = (
        db.query(AIResult)
        .filter(AIResult.report_id == report_id)
        .order_by(AIResult.id)
        .all()
    )
    return evaluate_report_ai_results(results)


@router.get(
    "/worker/reports/{report_id}/evidence/{evidence_id}",
    include_in_schema=False,
)
def get_evidence_for_ai_worker(
    report_id: int,
    evidence_id: int,
    _worker: None = Depends(require_ai_worker),
    db: Session = Depends(get_db),
):
    evidence = (
        db.query(Evidence)
        .filter(
            Evidence.id == evidence_id,
            Evidence.report_id == report_id,
        )
        .first()
    )
    if evidence is None:
        raise HTTPException(status_code=404, detail="Image evidence not found")
    if evidence.file_type not in {"image/jpeg", "image/png"}:
        raise HTTPException(status_code=415, detail="Evidence is not a supported image")

    root = Path(settings.evidence_storage_path).resolve()
    stored_path = (root / evidence.storage_key).resolve()
    if stored_path.parent != root or not stored_path.is_file():
        raise HTTPException(status_code=404, detail="Evidence file not found")
    return FileResponse(
        stored_path,
        media_type=evidence.file_type,
        filename=evidence.file_name or "evidence",
    )


@router.post("/reports/{report_id}/ocr-result", status_code=status.HTTP_201_CREATED)
def receive_ocr_result(
    report_id: int,
    request: OCRResultRequest,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(require_ai_worker_or_roles),
):
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    result = save_ocr_result(db, report, request)
    add_audit_log(
        db,
        current_user.id if current_user is not None else None,
        "OCR_RESULT",
        "report",
        report_id,
    )
    db.commit()
    db.refresh(result)
    return {"status": "stored", "result_id": result.id}


@router.get(
    "/reports/{report_id}/ocr-results",
    response_model=list[OCRResultResponse],
)
def list_ocr_results(
    report_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("ADMIN", "RTO")),
):
    if db.get(Report, report_id) is None:
        raise HTTPException(status_code=404, detail="Report not found")
    results = (
        db.query(OCRResult)
        .filter(OCRResult.report_id == report_id)
        .order_by(OCRResult.created_at, OCRResult.id)
        .all()
    )
    return [
        {
            "id": result.id,
            "report_id": result.report_id,
            "number_plate_text": result.normalized_text,
            "raw_text": result.raw_text,
            "confidence_score": result.confidence,
            "engine_version": result.engine_version,
            "needs_review": result.needs_review == "true",
            "processing_status": result.status,
            "created_at": result.created_at,
        }
        for result in results
    ]


@router.get(
    "/reports/{report_id}/ocr-status",
    response_model=OCRJobStatusResponse,
)
def ocr_job_status(
    report_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("ADMIN", "RTO")),
):
    if db.get(Report, report_id) is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return {
        "report_id": report_id,
        "jobs": get_ocr_job_statuses(db, report_id),
    }
