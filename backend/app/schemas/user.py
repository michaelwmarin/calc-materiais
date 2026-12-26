"""Admin user management schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr

from app.schemas.fields import FullName, NewPassword


class UserOut(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    totp_enabled: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class UserCreate(BaseModel):
    email: EmailStr
    full_name: FullName
    password: NewPassword
    role: Literal["admin", "user"] = "user"
    is_active: bool = True


class UserUpdate(BaseModel):
    full_name: FullName | None = None
    role: Literal["admin", "user"] | None = None
    is_active: bool | None = None


class AdminResetPasswordRequest(BaseModel):
    new_password: NewPassword
