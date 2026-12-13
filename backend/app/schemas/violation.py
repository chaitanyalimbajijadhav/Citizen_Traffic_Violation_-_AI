import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ViolationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_number: str | None = Field(default=None, max_length=30)
    violation_type: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    location_address: str | None = Field(default=None, max_length=500)

    @field_validator("vehicle_number")
    @classmethod
    def normalize_vehicle_number(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = re.sub(r"\s+", "", value).upper()
        if not normalized:
            return None
        if not re.fullmatch(r"[A-Z0-9-]{3,30}", normalized):
            raise ValueError("Vehicle number contains unsupported characters")
        return normalized

    @field_validator("violation_type")
    @classmethod
    def validate_violation_type(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Violation type is required")
        if not re.fullmatch(r"[A-Za-z0-9 _-]+", value):
            raise ValueError("Violation type contains unsupported characters")
        return value

    @field_validator("description", "location_address")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class ViolationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    citizen_id: int
    vehicle_number: str | None
    violation_type: str | None
    description: str | None
    latitude: float
    longitude: float
    location_address: str | None
    report_status: str
    submitted_at: datetime
    updated_at: datetime


class ViolationListResponse(BaseModel):
    items: list[ViolationResponse]
    total: int
    page: int
    page_size: int

