
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CheckinCreate(BaseModel):
    started_at: datetime
    ended_at: datetime
    topic_note: str = Field(
        min_length=10,
        max_length=500,
    )

    @field_validator("topic_note")
    @classmethod
    def validate_topic_note(cls, value: str) -> str:
        value = value.strip()

        if len(value) < 10:
            raise ValueError("Topic note must contain at least 10 characters.")

        return value


class CheckinResponse(BaseModel):
    id: int
    user_id: int
    started_at: datetime
    ended_at: datetime
    duration_minutes: int
    topic_note: str
    created_at: datetime
    voided_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class CheckinFeedItem(CheckinResponse):
    user_name: str
    reactions: dict[str, int]
    my_reaction: str | None = None
