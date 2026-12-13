from pydantic import BaseModel, ConfigDict, Field

from app.schemas.violation import ViolationListResponse


class ReportStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str = Field(min_length=1, max_length=50)
    remarks: str | None = Field(default=None, max_length=2000)


class ReportStatusResponse(BaseModel):
    report_id: int
    old_status: str | None
    new_status: str
    remarks: str | None


class DashboardSummary(BaseModel):
    total_reports: int
    by_status: dict[str, int]


class AnalyticsCategory(BaseModel):
    category: str
    count: int


class AnalyticsDay(BaseModel):
    date: str
    count: int


class ProcessingAnalytics(BaseModel):
    total: int
    by_status: dict[str, int]


class ReviewAnalytics(BaseModel):
    total_decisions: int
    reviewer_count: int
    by_decision: dict[str, int]


class AdminAnalytics(DashboardSummary):
    categories: list[AnalyticsCategory]
    reports_over_time: list[AnalyticsDay]
    ai_processing: ProcessingAnalytics
    ocr_processing: ProcessingAnalytics
    reviews: ReviewAnalytics


class AdminReportListResponse(ViolationListResponse):
    model_config = ConfigDict(from_attributes=True)
