from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import require_roles
from app.db.database import get_db
from app.models.report import Report
from app.models.result import AIResult, OCRResult
from app.models.review import Review
from app.models.user import User
from app.schemas.admin import (
    AdminAnalytics,
    DashboardSummary,
    ReportStatusResponse,
    ReportStatusUpdate,
)
from app.schemas.violation import ViolationListResponse, ViolationResponse
from app.services.audit_service import add_audit_log
from app.services.violation_service import transition_report_status

router = APIRouter()


@router.patch(
    "/reports/{report_id}/status",
    response_model=ReportStatusResponse,
)
def update_report_status(
    report_id: int,
    request: ReportStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "RTO")),
):
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    old_status = report.report_status
    history = transition_report_status(
        db,
        report,
        request.status,
        current_user.id,
        request.remarks,
    )
    db.add(
        Review(
            report_id=report.id,
            reviewer_id=current_user.id,
            action=history.new_status,
            notes=request.remarks,
            decision_status=history.new_status,
        )
    )
    add_audit_log(
        db,
        current_user.id,
        "UPDATE_REPORT_STATUS",
        "report",
        report.id,
        {"old_status": old_status, "new_status": history.new_status},
    )
    db.commit()
    return {
        "report_id": report.id,
        "old_status": old_status,
        "new_status": history.new_status,
        "remarks": request.remarks,
    }


@router.get("/dashboard/summary", response_model=DashboardSummary)
def dashboard_summary(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("ADMIN", "RTO")),
):
    rows = (
        db.query(Report.report_status, func.count(Report.id))
        .group_by(Report.report_status)
        .all()
    )
    by_status = {report_status: count for report_status, count in rows}
    return {"total_reports": sum(by_status.values()), "by_status": by_status}


@router.get("/analytics", response_model=AdminAnalytics)
def admin_analytics(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("ADMIN", "RTO")),
):
    status_rows = (
        db.query(Report.report_status, func.count(Report.id))
        .group_by(Report.report_status)
        .all()
    )
    by_status = {report_status: count for report_status, count in status_rows}

    category = func.coalesce(
        func.nullif(func.trim(Report.violation_type), ""),
        "Unspecified",
    )
    category_rows = (
        db.query(category, func.count(Report.id))
        .group_by(category)
        .order_by(func.count(Report.id).desc(), category.asc())
        .all()
    )

    today = datetime.now(timezone.utc).date()
    window_start = datetime.combine(
        today - timedelta(days=29),
        datetime.min.time(),
    ).replace(tzinfo=timezone.utc)
    report_day = func.date(Report.submitted_at)
    daily_rows = (
        db.query(report_day, func.count(Report.id))
        .filter(Report.submitted_at >= window_start)
        .group_by(report_day)
        .order_by(report_day)
        .all()
    )

    ai_status = func.upper(AIResult.processing_status)
    ai_rows = (
        db.query(ai_status, func.count(AIResult.id))
        .group_by(ai_status)
        .all()
    )
    ai_by_status = {status: count for status, count in ai_rows if status is not None}

    ocr_status = func.upper(OCRResult.status)
    ocr_rows = (
        db.query(ocr_status, func.count(OCRResult.id))
        .group_by(ocr_status)
        .all()
    )
    ocr_by_status = {status: count for status, count in ocr_rows if status is not None}

    review_rows = (
        db.query(func.upper(Review.decision_status), func.count(Review.id))
        .group_by(func.upper(Review.decision_status))
        .all()
    )
    by_decision = {decision: count for decision, count in review_rows}
    reviewer_count = (
        db.query(func.count(func.distinct(Review.reviewer_id))).scalar() or 0
    )

    return {
        "total_reports": sum(by_status.values()),
        "by_status": by_status,
        "categories": [
            {"category": category_name, "count": count}
            for category_name, count in category_rows
        ],
        "reports_over_time": [
            {
                "date": report_date.isoformat()
                if hasattr(report_date, "isoformat")
                else str(report_date),
                "count": count,
            }
            for report_date, count in daily_rows
        ],
        "ai_processing": {
            "total": sum(ai_by_status.values()),
            "by_status": ai_by_status,
        },
        "ocr_processing": {
            "total": sum(ocr_by_status.values()),
            "by_status": ocr_by_status,
        },
        "reviews": {
            "total_decisions": sum(by_decision.values()),
            "reviewer_count": reviewer_count,
            "by_decision": by_decision,
        },
    }


@router.get("/reports", response_model=ViolationListResponse)
def admin_reports(
    report_status: str | None = Query(default=None, alias="status", max_length=50),
    violation_type: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("ADMIN", "RTO")),
):
    query = db.query(Report)
    if report_status:
        query = query.filter(Report.report_status == report_status.strip().upper())
    if violation_type:
        query = query.filter(func.lower(Report.violation_type) == violation_type.strip().lower())
    total = query.count()
    reports = (
        query.order_by(Report.submitted_at.desc(), Report.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "items": [ViolationResponse.model_validate(report) for report in reports],
        "total": total,
        "page": page,
        "page_size": page_size,
    }
