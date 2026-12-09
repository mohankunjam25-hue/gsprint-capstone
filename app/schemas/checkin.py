from datetime import datetime, timedelta

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class CheckinCreate(BaseModel):
    started_at: datetime
    ended_at: datetime | None = None
    duration_minutes: int | None = None
    subject_id: int | None = None
    pod_id: int | None = None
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

    @model_validator(mode="after")
    def resolve_ended_at(self):
        if self.ended_at is None:
            if self.duration_minutes is None:
                raise ValueError("Either ended_at or duration_minutes must be provided.")
            self.ended_at = self.started_at + timedelta(minutes=self.duration_minutes)
        return self


class CheckinResponse(BaseModel):
    id: int
    user_id: int
    pod_id: int | None = None
    subject_id: int | None = None
    rescue_id: int | None = None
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
