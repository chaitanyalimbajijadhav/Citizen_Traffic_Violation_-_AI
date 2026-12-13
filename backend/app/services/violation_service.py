from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.report import Report
from app.models.status_history import ReportStatusHistory
from app.models.user import User
from app.schemas.violation import ViolationCreate

ALLOWED_STATUS_TRANSITIONS = {
    "SUBMITTED": {"AI_PROCESSING", "UNDER_REVIEW", "REJECTED"},
    "AI_PROCESSING": {"AI_COMPLETED", "NEEDS_REVIEW", "UNDER_REVIEW"},
    "AI_COMPLETED": {"UNDER_REVIEW", "NEEDS_REVIEW"},
    "UNDER_REVIEW": {"ACCEPTED", "REJECTED", "NEEDS_REVIEW", "CLOSED"},
    "NEEDS_REVIEW": {"UNDER_REVIEW", "CLOSED"},
    "ACCEPTED": {"CLOSED"},
    "REJECTED": {"CLOSED"},
    "CLOSED": set(),
}


def create_report(db: Session, citizen: User, request: ViolationCreate) -> Report:
    report = Report(
        citizen_id=citizen.id,
        vehicle_id=None,
        vehicle_number=request.vehicle_number,
        violation_type=request.violation_type,
        description=request.description,
        latitude=request.latitude,
        longitude=request.longitude,
        location_address=request.location_address,
        status="SUBMITTED",
        report_status="SUBMITTED",
    )
    db.add(report)
    db.flush()
    db.add(
        ReportStatusHistory(
            report_id=report.id,
            old_status=None,
            new_status="SUBMITTED",
            remarks="Report submitted",
            updated_by=citizen.id,
        )
    )
    return report


def get_report_for_user(db: Session, report_id: int, user: User) -> Report | None:
    query = db.query(Report).filter(Report.id == report_id)
    if user.role == "CITIZEN":
        query = query.filter(Report.citizen_id == user.id)
    return query.first()


def transition_report_status(
    db: Session,
    report: Report,
    new_status: str,
    updated_by: int | None,
    remarks: str | None,
) -> ReportStatusHistory:
    new_status = new_status.strip().upper()
    old_status = report.report_status
    if new_status == old_status:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Report is already in the requested status",
        )
    if new_status not in ALLOWED_STATUS_TRANSITIONS.get(old_status, set()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status transition: {old_status} -> {new_status}",
        )

    report.report_status = new_status
    report.status = new_status
    history = ReportStatusHistory(
        report_id=report.id,
        old_status=old_status,
        new_status=new_status,
        remarks=remarks,
        updated_by=updated_by,
    )
    db.add(history)
    return history
