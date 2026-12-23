"""Reusable field types shared by the authentication and user management schemas."""

from typing import Annotated

from pydantic import Field, StringConstraints

NewPassword = Annotated[str, Field(min_length=8, max_length=128)]
FullName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=160)
]
