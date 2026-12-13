from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.auth import UserResponse


class CitizenProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phone_number: str | None = Field(default=None, max_length=30)
    address: str | None = Field(default=None, max_length=500)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    pincode: str | None = Field(default=None, min_length=4, max_length=12)

    @field_validator("phone_number", "address", "city", "state", "pincode")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class CitizenProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    address: str | None
    city: str | None
    state: str | None
    pincode: str | None


class CitizenMeResponse(BaseModel):
    user: UserResponse
    profile: CitizenProfileResponse

