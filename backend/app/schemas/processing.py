from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    FiniteFloat,
    model_validator,
)


ProcessingStatus = Literal[
    "QUEUED",
    "PROCESSING",
    "COMPLETED",
    "FAILED",
    "NEEDS_REVIEW",
]


class AIDetection(BaseModel):
    violation: str = Field(min_length=1, max_length=100)
    confidence: FiniteFloat = Field(ge=0, le=1)
    bbox: list[FiniteFloat] = Field(min_length=4, max_length=4)
    needs_review: bool
    human_review: bool = False


class AIResultRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    job_id: UUID | None = None
    detected_violation: str = Field(
        min_length=1,
        max_length=100,
        validation_alias=AliasChoices("detected_violation", "violation"),
    )
    confidence_score: FiniteFloat = Field(
        ge=0,
        le=1,
        validation_alias=AliasChoices("confidence_score", "confidence"),
    )
    vehicle_number: str | None = Field(default=None, max_length=30)
    processing_status: ProcessingStatus = "COMPLETED"
    needs_review: bool = False
    model_version: str | None = Field(default=None, max_length=100)
    bbox: list[FiniteFloat] | None = Field(default=None, min_length=4, max_length=4)
    detections: list[AIDetection] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def summary_matches_primary_detection(self) -> "AIResultRequest":
        if self.detections:
            primary = max(self.detections, key=lambda detection: detection.confidence)
            if (
                self.detected_violation != primary.violation
                or self.confidence_score != primary.confidence
                or self.bbox != primary.bbox
                or self.needs_review
                != any(detection.needs_review for detection in self.detections)
            ):
                raise ValueError(
                    "AI result summary must match its highest-confidence detection"
                )
        return self


class AIResultResponse(BaseModel):
    id: int
    report_id: int
    job_id: UUID | None
    detected_violation: str
    confidence_score: float
    bbox: list[float] | None
    detections: list[AIDetection]
    needs_review: bool
    processing_status: str
    model_version: str | None


class RuleEvaluationResponse(BaseModel):
    ai_result_id: int
    detection_index: int | None
    processing_status: str
    evaluation_status: Literal["COMPLETED", "SKIPPED", "NO_DETECTIONS"]
    violation: str
    confidence_score: float
    bbox: list[float] | None
    suggestion: str | None
    needs_review: bool
    reason: str | None


class OCRResultResponse(BaseModel):
    id: int
    report_id: int
    number_plate_text: str | None
    raw_text: str | None
    confidence_score: float
    engine_version: str | None
    needs_review: bool
    processing_status: str
    created_at: datetime


class EvidenceJobStatusItem(BaseModel):
    evidence_id: int
    job_id: str | None
    status: str


class OCRJobStatusResponse(BaseModel):
    report_id: int
    jobs: list[EvidenceJobStatusItem]


class AIJobStatusResponse(BaseModel):
    report_id: int
    jobs: list[EvidenceJobStatusItem]


class OCRResultRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    vehicle_number: str | None = Field(
        default=None,
        max_length=30,
        validation_alias=AliasChoices("vehicle_number", "normalized_text"),
    )
    raw_text: str | None = Field(default=None, max_length=100)
    confidence_score: float = Field(
        ge=0,
        le=1,
        validation_alias=AliasChoices("confidence_score", "confidence"),
    )
    ocr_status: ProcessingStatus = Field(
        default="COMPLETED",
        validation_alias=AliasChoices("ocr_status", "status"),
    )
    needs_review: bool = False
    engine_version: str | None = Field(default=None, max_length=100)


class ProcessingStatusResponse(BaseModel):
    report_id: int
    job_id: str | None
    status: str


class ProcessingResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    report_id: int
    detected_violation: str | None
    confidence_score: float | None
    vehicle_number: str | None
    processing_status: str | None
    ocr_status: str | None
    processed_at: datetime | None

