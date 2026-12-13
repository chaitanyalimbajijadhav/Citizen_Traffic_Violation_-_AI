from datetime import datetime

from pydantic import BaseModel, ConfigDict


class EvidenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    report_id: int
    file_name: str | None
    file_type: str
    file_size: int
    uploaded_at: datetime
    ai_job_id: str | None = None
    ai_job_status: str | None = None
    ocr_job_id: str | None = None
    ocr_job_status: str | None = None

