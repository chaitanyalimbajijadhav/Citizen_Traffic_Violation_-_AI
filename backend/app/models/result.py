from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship, synonym

from app.db.base import Base


class AIResult(Base):
    __tablename__ = "ai_results"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    report_id: Mapped[int] = mapped_column(
        ForeignKey("reports.id"), nullable=False, index=True
    )
    job_id: Mapped[str | None] = mapped_column(String(36), unique=True, index=True)
    model_version: Mapped[str | None] = mapped_column(String(100))
    detected_class: Mapped[str] = mapped_column(String(100), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_json: Mapped[str | None] = mapped_column(Text)
    detections_json: Mapped[str | None] = mapped_column(Text)
    needs_review: Mapped[str] = mapped_column(String(10), nullable=False, default="false")
    processing_status: Mapped[str] = mapped_column(String(50), nullable=False, default="COMPLETED")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    detected_violation = synonym("detected_class")
    confidence_score = synonym("confidence")
    detection_status = synonym("processing_status")
    report: Mapped["Report"] = relationship(back_populates="ai_results")


class OCRResult(Base):
    __tablename__ = "ocr_results"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    report_id: Mapped[int] = mapped_column(
        ForeignKey("reports.id"), nullable=False, index=True
    )
    raw_text: Mapped[str | None] = mapped_column(String(100))
    normalized_text: Mapped[str | None] = mapped_column(String(100))
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    engine_version: Mapped[str | None] = mapped_column(String(100))
    needs_review: Mapped[str] = mapped_column(String(10), nullable=False, default="false")
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="COMPLETED")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    number_plate_text = synonym("normalized_text")
    confidence_score = synonym("confidence")
    ocr_status = synonym("status")
    report: Mapped["Report"] = relationship(back_populates="ocr_results")
