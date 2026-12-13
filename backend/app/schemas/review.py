from pydantic import BaseModel, ConfigDict, Field


class ReviewCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: str = Field(min_length=1, max_length=50)
    status: str = Field(min_length=1, max_length=50)
    notes: str | None = Field(default=None, max_length=2000)
