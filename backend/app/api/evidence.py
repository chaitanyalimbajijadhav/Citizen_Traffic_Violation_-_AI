from pathlib import Path
import logging
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_current_user, require_roles
from app.db.database import get_db
from app.models.evidence import Evidence
from app.models.report import Report
from app.models.user import User
from app.schemas.evidence import EvidenceResponse
from app.services.audit_service import add_audit_log
from app.services.evidence_service import store_upload
from app.services.processing_service import enqueue_ai_job, enqueue_ocr_job
from app.services.processing_service import save_ai_result
from app.schemas.processing import AIResultRequest
from app.services.violation_service import transition_report_status

router = APIRouter()
logger = logging.getLogger(__name__)


def _run_inline_ai(db: Session, report: Report, evidence: Evidence) -> str:
    import sys
    ai_service_root = Path(__file__).resolve().parents[3] / "ai-service"
    if str(ai_service_root) not in sys.path:
        sys.path.insert(0, str(ai_service_root))
    from traffic_ai.inference.yolo_detector import YOLODetector

    model_path = Path(__file__).resolve().parents[3] / "ai-service" / "models" / "best.pt"
    detector = YOLODetector.from_settings(model_path, confidence_threshold=0.25)
    stored_path = (
        settings.evidence_storage_path.resolve() / evidence.storage_key
    ).resolve()
    detections = detector.predict(stored_path)
    serialized = [
        {
            "violation": item.violation,
            "confidence": item.confidence,
            "bbox": item.bbox,
            "needs_review": item.needs_review,
        }
        for item in detections
    ]
    primary = max(serialized, key=lambda item: item["confidence"]) if serialized else None
    needs_review = any(item["needs_review"] for item in serialized)
    request = AIResultRequest(
        job_id=uuid4(),
        detected_violation=primary["violation"] if primary else "UNKNOWN",
        confidence_score=primary["confidence"] if primary else 0.0,
        bbox=primary["bbox"] if primary else None,
        detections=serialized,
        needs_review=needs_review,
        processing_status="NEEDS_REVIEW" if needs_review else "COMPLETED",
        model_version=model_path.name,
    )
    result, _created = save_ai_result(db, report, request)
    db.add(result)
    db.flush()
    new_status = "NEEDS_REVIEW" if needs_review else "AI_COMPLETED"
    if report.report_status == "SUBMITTED":
        transition_report_status(
            db,
            report,
            "AI_PROCESSING",
            None,
            "Synchronous YOLO inference started",
        )
        db.flush()
    transition_report_status(
        db,
        report,
        new_status,
        None,
        "Synchronous YOLO inference completed",
    )
    db.commit()
    return "COMPLETED"


def _run_inline_ocr(db: Session, report: Report, evidence: Evidence) -> str:
    import sys

    ocr_root = Path(__file__).resolve().parents[3] / "ocr"
    if str(ocr_root) not in sys.path:
        sys.path.insert(0, str(ocr_root))
    from ocr_service import process_plate_image
    from app.schemas.processing import OCRResultRequest

    stored_path = (
        settings.evidence_storage_path.resolve() / evidence.storage_key
    ).resolve()
    result = process_plate_image(str(stored_path))
    request = OCRResultRequest(
        vehicle_number=result["normalized_text"] or None,
        raw_text=result["raw_text"] or None,
        confidence_score=result["confidence"],
        needs_review=result["needs_review"],
        ocr_status="NEEDS_REVIEW" if result["needs_review"] else "COMPLETED",
        engine_version="rapidocr-onnxruntime",
    )
    from app.services.processing_service import save_ocr_result

    saved = save_ocr_result(db, report, request)
    db.commit()
    db.refresh(saved)
    return "COMPLETED"


@router.post(
    "/upload/{report_id}",
    response_model=EvidenceResponse,
    status_code=status.HTTP_201_CREATED,
)
@router.post(
    "/reports/{report_id}",
    response_model=EvidenceResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
async def upload_evidence(
    report_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    if current_user.role == "CITIZEN" and report.citizen_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not allowed")
    if current_user.role not in {"CITIZEN", "ADMIN", "RTO"}:
        raise HTTPException(status_code=403, detail="Not allowed")

    storage_key, original_name, file_size, digest, normalized_type = await store_upload(file)
    evidence = Evidence(
        report_id=report.id,
        original_filename=original_name,
        storage_key=storage_key,
        file_type=normalized_type,
        file_size=file_size,
        sha256=digest,
        metadata_json="{}",
    )
    try:
        db.add(evidence)
        db.flush()
        add_audit_log(db, current_user.id, "UPLOAD_EVIDENCE", "evidence", evidence.id)
        db.commit()
        db.refresh(evidence)
    except Exception:
        db.rollback()
        stored_path = (settings.evidence_storage_path / storage_key).resolve()
        stored_path.unlink(missing_ok=True)
        raise

    ai_job_id = None
    ai_job_status = "NOT_QUEUED"
    ocr_job_id = None
    ocr_job_status = "NOT_QUEUED"
    if (
        evidence.file_type in {"image/jpeg", "image/png"}
        and report.report_status in {"SUBMITTED", "AI_PROCESSING"}
    ):
        try:
            ai_job_id = enqueue_ai_job(report.id, evidence.id)
            if report.report_status == "SUBMITTED":
                transition_report_status(
                    db,
                    report,
                    "AI_PROCESSING",
                    current_user.id,
                    "AI processing queued after evidence upload",
                )
                add_audit_log(
                    db,
                    current_user.id,
                    "AI_JOB_QUEUED",
                    "report",
                    report.id,
                    {"evidence_id": evidence.id, "job_id": ai_job_id},
                )
                db.commit()
            ai_job_status = "QUEUED"
        except HTTPException as error:
            db.rollback()
            logger.warning(
                "AI processing was not queued for report %s: %s",
                report.id,
                error.detail,
            )
            try:
                ai_job_status = _run_inline_ai(db, report, evidence)
            except Exception as inline_error:
                logger.exception(
                    "Synchronous YOLO inference failed for report %s",
                    report.id,
                )
                ai_job_status = "QUEUE_UNAVAILABLE"
        try:
            ocr_job_id = enqueue_ocr_job(report.id, evidence.id)
            ocr_job_status = "QUEUED"
        except HTTPException as error:
            logger.warning(
                "OCR processing was not queued for report %s: %s",
                report.id,
                error.detail,
            )
            try:
                ocr_job_status = _run_inline_ocr(db, report, evidence)
            except Exception as inline_error:
                logger.exception(
                    "Synchronous OCR inference failed for report %s",
                    report.id,
                )
                ocr_job_status = "QUEUE_UNAVAILABLE"

    response = EvidenceResponse.model_validate(evidence).model_dump()
    response["ai_job_id"] = ai_job_id
    response["ai_job_status"] = ai_job_status
    response["ocr_job_id"] = ocr_job_id
    response["ocr_job_status"] = ocr_job_status
    return response


@router.get("/{evidence_id}")
def get_evidence(
    evidence_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    evidence = db.get(Evidence, evidence_id)
    if evidence is None:
        raise HTTPException(status_code=404, detail="Evidence not found")
    report = db.get(Report, evidence.report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Evidence not found")
    if current_user.role == "CITIZEN" and report.citizen_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not allowed")
    if current_user.role not in {"CITIZEN", "ADMIN", "RTO"}:
        raise HTTPException(status_code=403, detail="Not allowed")

    root = settings.evidence_storage_path.resolve()
    stored_path = (root / evidence.storage_key).resolve()
    if stored_path.parent != root or not stored_path.is_file():
        raise HTTPException(status_code=404, detail="Evidence file not found")
    return FileResponse(
        stored_path,
        media_type=evidence.file_type,
        filename=evidence.file_name or "evidence",
    )


@router.get(
    "/reports/{report_id}",
    response_model=list[EvidenceResponse],
)
def list_report_evidence(
    report_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("ADMIN", "RTO")),
):
    if db.get(Report, report_id) is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return (
        db.query(Evidence)
        .filter(Evidence.report_id == report_id)
        .order_by(Evidence.created_at, Evidence.id)
        .all()
    )
