from pydantic import BaseModel, Field, field_validator


def normalize_email(value: str) -> str:
    value = value.strip().lower()

    if "@" not in value or value.startswith("@"):
        raise ValueError("Enter a valid email address")

    if value.count("@") != 1:
        raise ValueError("Enter a valid email address")

    local_part, domain = value.rsplit("@", 1)

    if not local_part or not domain or "." not in domain:
        raise ValueError("Enter a valid email address")

    return value


class RegisterRequest(BaseModel):
    organization_name: str = Field(min_length=2, max_length=150)
    full_name: str = Field(min_length=2, max_length=150)
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("organization_name", "full_name")
    @classmethod
    def normalize_names(cls, value: str) -> str:
        value = value.strip()

        if len(value) < 2:
            raise ValueError("Must contain at least 2 characters")

        return value

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return normalize_email(value)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return normalize_email(value)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class AuthenticatedUserResponse(BaseModel):
    id: int
    tenant_id: int
    full_name: str
    email: str
    role: str
