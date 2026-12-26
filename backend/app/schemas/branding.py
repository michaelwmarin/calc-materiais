"""Branding of the PDF reports (Identidade no PDF)."""

from datetime import datetime
import re

from email_validator import EmailNotValidError, validate_email
from pydantic import BaseModel, Field, field_validator

from app.models.branding import COMPANY_NAME_MAX, EMAIL_MAX, PHONE_MAX, REGISTRATION_MAX, WEBSITE_MAX

_PHONE = re.compile(r"[\d ()+./-]+")
_WEBSITE = re.compile(r"(?:https?://)?(?:[\w-]+\.)+[^\W\d_]{2,}(?::\d{1,5})?(?:[/?#]\S*)?", re.IGNORECASE)


class BrandingUpdate(BaseModel):
    company_name: str | None = Field(default=None, max_length=COMPANY_NAME_MAX)
    phone: str | None = Field(default=None, max_length=PHONE_MAX)
    email: str | None = Field(default=None, max_length=EMAIL_MAX)
    website: str | None = Field(default=None, max_length=WEBSITE_MAX)
    registration: str | None = Field(default=None, max_length=REGISTRATION_MAX)

    @field_validator("*", mode="before")
    @classmethod
    def _single_line(cls, value: object) -> object:
        """One line, without control characters; blank means not informed."""
        if not isinstance(value, str):
            return value
        return " ".join("".join(c if c.isprintable() else " " for c in value).split()) or None

    @field_validator("phone")
    @classmethod
    def _check_phone(cls, value: str | None) -> str | None:
        if value and (not _PHONE.fullmatch(value) or sum(c.isdigit() for c in value) < 8):
            raise ValueError("Informe um telefone válido, com DDD.")
        return value

    @field_validator("email")
    @classmethod
    def _check_email(cls, value: str | None) -> str | None:
        if value:
            try:
                validate_email(value, check_deliverability=False)
            except EmailNotValidError as exc:
                raise ValueError("Informe um e-mail comercial válido.") from exc
        return value

    @field_validator("website")
    @classmethod
    def _check_website(cls, value: str | None) -> str | None:
        """Only text in the report: the address is never opened by the server."""
        if value and not _WEBSITE.fullmatch(value):
            raise ValueError("Informe um site válido, como www.exemplo.com.br.")
        return value


class BrandingOut(BaseModel):
    company_name: str | None = None
    phone: str | None = None
    email: str | None = None
    website: str | None = None
    registration: str | None = None
    has_logo: bool = False
    logo_updated_at: datetime | None = None

    model_config = {"from_attributes": True}
