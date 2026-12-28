"""Schemas of the switches of the instance."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, StrictBool


class RegistrationSettingsUpdate(BaseModel):
    """`null` goes back to the value of the environment. The field is required: `{}` must not mean that."""

    model_config = ConfigDict(extra="forbid")

    public_registration_enabled: StrictBool | None


class RegistrationSettingsOut(BaseModel):
    effective: bool
    # What was chosen in the panel; null when the environment decides
    saved: bool | None
    server_default: bool
    updated_at: datetime | None
