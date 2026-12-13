from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint("latitude >= -90 AND latitude <= 90", name="ck_reports_latitude"),
        CheckConstraint("longitude >= -180 AND longitude <= 180", name="ck_reports_longitude"),
        Index("ix_reports_citizen_status_submitted", "citizen_id", "report_status", "submitted_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    citizen_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), nullable=False, index=True
    )

    # Legacy M5 columns are retained for existing installations.
    vehicle_id: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="SUBMITTED")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    occurred_at: Mapped[datetime | None] = mapped_column(DateTime())

    vehicle_number: Mapped[str | None] = mapped_column(String(30))
    violation_type: Mapped[str | None] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    location_address: Mapped[str | None] = mapped_column(String(500))
    report_status: Mapped[str] = mapped_column(String(50), nullable=False, default="SUBMITTED")
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        onupdate=func.now(),
    )

    citizen: Mapped["User"] = relationship(back_populates="reports")
    evidence: Mapped[list["Evidence"]] = relationship(
        back_populates="report", cascade="all, delete-orphan"
    )
    ai_results: Mapped[list["AIResult"]] = relationship(
        back_populates="report", cascade="all, delete-orphan"
    )
    ocr_results: Mapped[list["OCRResult"]] = relationship(
        back_populates="report", cascade="all, delete-orphan"
    )
    reviews: Mapped[list["Review"]] = relationship(
        back_populates="report", cascade="all, delete-orphan"
    )
    status_history: Mapped[list["ReportStatusHistory"]] = relationship(
        back_populates="report",
        cascade="all, delete-orphan",
        order_by="ReportStatusHistory.created_at",
    )
