"""SMTP and system settings schemas."""

from pydantic import BaseModel, EmailStr, Field


class SmtpSettingsIn(BaseModel):
    host: str = Field(default="", max_length=255)
    port: int = Field(default=587, ge=1, le=65535)
    username: str = Field(default="", max_length=255)
    password: str | None = Field(default=None, max_length=255)
    from_email: str = Field(default="noreply@calcmateriais.com", max_length=255)
    use_tls: bool = True


class SmtpSettingsOut(BaseModel):
    host: str
    port: int
    username: str
    has_password: bool
    from_email: str
    use_tls: bool


class SmtpTestRequest(BaseModel):
    to_email: EmailStr
