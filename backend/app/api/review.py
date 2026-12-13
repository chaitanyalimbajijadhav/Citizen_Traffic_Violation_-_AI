from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import require_roles
from app.db.database import get_db
from app.models.report import Report
from app.models.review import Review
from app.models.user import User
from app.schemas.review import ReviewCreate
from app.services.audit_service import add_audit_log
from app.services.violation_service import transition_report_status

router = APIRouter()


@router.post("/reports/{report_id}")
def review_report(
    report_id: int,
    request: ReviewCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "RTO")),
):
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    transition_report_status(
        db, report, request.status, current_user.id, request.notes
    )
    db.add(
        Review(
            report_id=report.id,
            reviewer_id=current_user.id,
            action=request.action,
            notes=request.notes,
            decision_status=report.report_status,
        )
    )
    add_audit_log(db, current_user.id, "REVIEW_REPORT", "report", report.id)
    db.commit()
    return {"report_id": report.id, "status": report.report_status, "message": "Review saved"}
