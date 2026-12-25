"""Reusable field types shared by the authentication and user management schemas."""

from typing import Annotated

from pydantic import Field, StringConstraints

NewPassword = Annotated[str, Field(min_length=8, max_length=128)]
# Names of projects and rooms: blank text is rejected
PROJECT_NAME_MAX = 180
ProjectName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=PROJECT_NAME_MAX)
]
RoomName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=140)]
FullName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=160)
]
