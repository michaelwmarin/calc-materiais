"""Terms of use, privacy policy and contact of the instance."""

import re
from urllib.parse import urlsplit

from email_validator import EmailNotValidError, validate_email
from pydantic import BaseModel, ConfigDict, field_validator

from app.models.legal import CONTACT_EMAIL_MAX, CONTACT_URL_MAX, DOCUMENT_MAX, OPERATOR_NAME_MAX
from app.models.user import User
from app.schemas.fields import UtcDatetime

BODY_MAX = 20_000
# Recorded with each public sign-up, in a column shorter than the one of legal_settings
VERSION_MAX: int = User.__table__.c.terms_version.type.length

# Label used in the messages, limit and whether it may have several lines
_FIELDS = {
    "operator_name": ("O nome do responsável", OPERATOR_NAME_MAX, False),
    "contact_email": ("O e-mail de contato", CONTACT_EMAIL_MAX, False),
    "contact_url": ("O link de contato", CONTACT_URL_MAX, False),
    "document": ("O documento", DOCUMENT_MAX, False),
    "version": ("A versão dos termos", VERSION_MAX, False),
    "terms_body": ("O texto dos Termos de Uso", BODY_MAX, True),
    "privacy_body": ("O texto da Política de Privacidade", BODY_MAX, True),
}
# Control characters, line separators and the marks that reverse the direction of the text on the screen
_CONTROL = re.compile("[\x00-\x1f\x7f-\x9f\u2028\u2029\u202a-\u202e\u2066-\u2069]")
_CONTROL_EXCEPT_LINES = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u2028\u2029\u202a-\u202e\u2066-\u2069]")
# Narrower than the standard: "?" and "&" would add fields to the message opened by a mailto: link
_EMAIL = re.compile(r"[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+")
# No credentials ("https://known.site@other.site") nor characters that would leave the attribute or the address
_HTTP_URL = re.compile(r"https?://[^\s/?#@\\<>\"'`]+(?:[/?#][^\s\\<>\"'`]*)?", re.IGNORECASE)


class LegalSettingsUpdate(BaseModel):
    """Replaces everything. Blank means "not customised"; an unknown field is refused instead of erasing the right one."""

    model_config = ConfigDict(extra="forbid")

    operator_name: str | None = None
    contact_email: str | None = None
    contact_url: str | None = None
    document: str | None = None
    version: str | None = None
    terms_body: str | None = None
    privacy_body: str | None = None

    @field_validator("*")
    @classmethod
    def _clean(cls, value: str | None, info) -> str | None:
        label, limit, multiline = _FIELDS[info.field_name]
        text = (value or "").replace("\r\n", "\n").strip()
        if (_CONTROL_EXCEPT_LINES if multiline else _CONTROL).search(text):
            raise ValueError(f"{label} tem caracteres de controle não aceitos.")
        if len(text) > limit:
            raise ValueError(f"{label} deve ter no máximo {limit:,} caracteres.".replace(",", "."))
        return text or None

    @field_validator("contact_email")
    @classmethod
    def _check_email(cls, value: str | None) -> str | None:
        if value:
            try:
                if not _EMAIL.fullmatch(value):
                    raise EmailNotValidError
                validate_email(value, check_deliverability=False)
            except EmailNotValidError as exc:
                raise ValueError("Informe um e-mail de contato válido.") from exc
        return value

    @field_validator("contact_url")
    @classmethod
    def _check_url(cls, value: str | None) -> str | None:
        """It becomes a link in public pages: nothing but http and https."""
        if value:
            try:
                parts = urlsplit(value)
                valid = bool(_HTTP_URL.fullmatch(value) and parts.hostname and parts.port != 0)
            except ValueError:
                valid = False
            if not valid:
                raise ValueError("Informe um link de contato completo, começando com https:// ou http://.")
        return value


class LegalMetadata(BaseModel):
    """What is in force, empty when it is not set anywhere."""

    legal_operator_name: str
    legal_contact_email: str
    legal_contact_url: str
    legal_document: str
    legal_version: str


class PublicLegal(LegalMetadata):
    # Plain text, shown without interpreting HTML; None means the standard text of the pages
    terms_body: str | None
    privacy_body: str | None
    has_custom_terms: bool
    has_custom_privacy: bool


class LegalSaved(BaseModel):
    operator_name: str | None = None
    contact_email: str | None = None
    contact_url: str | None = None
    document: str | None = None
    version: str | None = None
    terms_body: str | None = None
    privacy_body: str | None = None

    model_config = ConfigDict(from_attributes=True)


class LegalDefaults(BaseModel):
    operator_name: str
    contact_email: str
    document: str
    version: str


class LegalPreset(BaseModel):
    operator_name: str
    document: str
    terms_body: str
    privacy_body: str


class LegalSettingsOut(BaseModel):
    saved: LegalSaved
    defaults: LegalDefaults
    effective: LegalMetadata
    updated_at: UtcDatetime | None
    open_source_preset: LegalPreset
