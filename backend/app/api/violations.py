from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
from app.db.database import get_db
from app.models.report import Report
from app.models.user import User
from app.schemas.violation import ViolationCreate, ViolationListResponse, ViolationResponse
from app.services.audit_service import add_audit_log
from app.services.violation_service import create_report, get_report_for_user

router = APIRouter()


def _paged_reports(db: Session, query, page: int, page_size: int):
    total = query.count()
    items = (
        query.order_by(Report.submitted_at.desc(), Report.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "items": [ViolationResponse.model_validate(item) for item in items],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/violations", response_model=ViolationResponse, status_code=status.HTTP_201_CREATED)
@router.post("/reports", response_model=ViolationResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def submit_violation(
    request: ViolationCreate,
    current_user: User = Depends(require_roles("CITIZEN")),
    db: Session = Depends(get_db),
):
    report = create_report(db, current_user, request)
    add_audit_log(db, current_user.id, "CREATE_REPORT", "report", report.id)
    db.commit()
    db.refresh(report)
    return report


@router.get("/violations/my-reports", response_model=ViolationListResponse)
def my_violations(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("CITIZEN")),
):
    query = db.query(Report).filter(Report.citizen_id == current_user.id)
    return _paged_reports(db, query, page, page_size)


@router.get("/violations", response_model=ViolationListResponse)
def list_violations(
    report_status: str | None = Query(default=None, alias="status", max_length=50),
    violation_type: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "RTO")),
):
    query = db.query(Report)
    if report_status:
        query = query.filter(Report.report_status == report_status.strip().upper())
    if violation_type:
        query = query.filter(func.lower(Report.violation_type) == violation_type.strip().lower())
    return _paged_reports(db, query, page, page_size)


@router.get("/reports", response_model=ViolationListResponse, include_in_schema=False)
def list_legacy_reports(
    report_status: str | None = Query(default=None, alias="status", max_length=50),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Report)
    if current_user.role == "CITIZEN":
        query = query.filter(Report.citizen_id == current_user.id)
    if report_status:
        query = query.filter(Report.report_status == report_status.strip().upper())
    return _paged_reports(db, query, page, page_size)


@router.get("/violations/{report_id}", response_model=ViolationResponse)
@router.get("/reports/{report_id}", response_model=ViolationResponse, include_in_schema=False)
def get_violation(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = get_report_for_user(db, report_id, current_user)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    return report
