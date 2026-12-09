from pydantic import BaseModel, ConfigDict, Field
from datetime import datetime
from typing import Optional


class RescueCreate(BaseModel):
    subject_id: int
    topic_note: str = Field(min_length=10, max_length=500)

class RescueComplete(BaseModel):
    duration_minutes: int = Field(
        ge=30,
        le=180,
        description="Rescue session duration in minutes"
    )


class RescueResponse(BaseModel):
    id: int
    pod_id: int
    requester_id: int
    helper_id: Optional[int] = None
    subject_id: int
    topic_note: str
    week_key: str
    status: str
    completed_at: Optional[datetime] = None
    duration_minutes: Optional[int] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RescueDetailResponse(RescueResponse):
    requester_name: str
    helper_name: Optional[str] = None
    subject_name: str
