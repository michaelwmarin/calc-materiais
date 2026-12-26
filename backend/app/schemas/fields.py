"""Reusable field types shared by the schemas."""

from datetime import UTC, datetime
from typing import Annotated

from pydantic import AfterValidator, Field, StringConstraints


def _as_utc(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)  # SQLite drops the zone


UtcDatetime = Annotated[datetime, AfterValidator(_as_utc)]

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
