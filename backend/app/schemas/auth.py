"""Authentication and 2FA schemas."""

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.fields import FullName, NewPassword


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class PublicAuthConfig(BaseModel):
    allow_public_registration: bool
    public_calculator_enabled: bool
    legal_operator_name: str
    legal_contact_email: str
    legal_document: str
    legal_version: str


class RegisterRequest(BaseModel):
    """Public sign-up payload; unknown fields such as `role` are ignored."""

    full_name: FullName
    email: EmailStr
    password: NewPassword
    # The default only exists so that a missing field gets the same message as `false`
    accepted_terms: bool = Field(default=False, validate_default=True)

    @field_validator("accepted_terms", mode="before")
    @classmethod
    def _require_acceptance(cls, value: object) -> object:
        if value is not True:
            raise ValueError(
                "Para criar a conta, é preciso concordar com os Termos de Uso e estar ciente da Política de Privacidade."
            )
        return value


class Verify2FARequest(BaseModel):
    temp_token: str = Field(min_length=10)
    code: str = Field(min_length=6, max_length=8)


class UserProfile(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    totp_enabled: bool

    model_config = {"from_attributes": True}


class AuthResponse(BaseModel):
    requires_2fa: bool = False
    temp_token: str | None = None
    access_token: str | None = None
    token_type: str = "bearer"
    user: UserProfile | None = None


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: NewPassword


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: NewPassword


class TwoFactorSetupResponse(BaseModel):
    secret: str
    otpauth_url: str
    qr_svg: str


class TwoFactorEnableRequest(BaseModel):
    code: str = Field(min_length=6, max_length=8)


class TwoFactorDisableRequest(BaseModel):
    password: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=6, max_length=8)
