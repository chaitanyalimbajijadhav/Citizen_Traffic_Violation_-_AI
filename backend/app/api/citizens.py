from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
from app.db.database import get_db
from app.models.citizen import CitizenProfile
from app.models.report import Report
from app.models.user import User
from app.schemas.user import CitizenMeResponse, CitizenProfileResponse, CitizenProfileUpdate
from app.schemas.violation import ViolationListResponse, ViolationResponse

router = APIRouter()


def _get_or_create_profile(db: Session, user: User) -> CitizenProfile:
    profile = db.query(CitizenProfile).filter_by(user_id=user.id).first()
    if profile is None:
        profile = CitizenProfile(user_id=user.id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


@router.get("/me", response_model=CitizenMeResponse)
def get_citizen_profile(
    current_user: User = Depends(require_roles("CITIZEN")),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, current_user)
    return {"user": current_user, "profile": profile}


@router.put("/me", response_model=CitizenMeResponse)
def update_citizen_profile(
    request: CitizenProfileUpdate,
    current_user: User = Depends(require_roles("CITIZEN")),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, current_user)
    values = request.model_dump(exclude_unset=True)
    phone_number = values.pop("phone_number", None)
    for field, value in values.items():
        setattr(profile, field, value)
    if "phone_number" in request.model_fields_set:
        current_user.phone_number = phone_number
    try:
        db.commit()
        db.refresh(profile)
        db.refresh(current_user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Phone number is already in use",
        ) from None
    return {"user": current_user, "profile": profile}


@router.get("/me/reports", response_model=ViolationListResponse)
def get_citizen_reports(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("CITIZEN")),
):
    query = db.query(Report).filter(Report.citizen_id == current_user.id)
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
