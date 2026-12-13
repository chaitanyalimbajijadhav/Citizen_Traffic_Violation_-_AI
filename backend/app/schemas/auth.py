from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def normalize_values(self):
        self.name = self.name.strip()
        self.email = str(self.email).strip().lower()
        if not self.name:
            raise ValueError("Name is required")
        return self


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: str = Field(min_length=1, max_length=128)
    identifier: str | None = Field(default=None, min_length=3, max_length=254)
    username: str | None = Field(default=None, min_length=3, max_length=254)
    email: EmailStr | None = None

    @model_validator(mode="after")
    def require_identifier(self):
        if not any((self.identifier, self.username, self.email)):
            raise ValueError("identifier, username, or email is required")
        return self

    @property
    def login_identifier(self) -> str:
        return str(self.identifier or self.username or self.email).strip()


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RegisterResponse(BaseModel):
    id: int
    name: str
    email: str
    role: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str | None
    phone_number: str | None
    role: str
    is_active: bool

