from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class PledgeCreate(BaseModel):
    target_sessions: int = Field(default=5, ge=3, le=7)
    target_minutes: int = Field(ge=120, le=1200)


class PledgeUpdate(BaseModel):
    target_sessions: int | None = Field(default=None, ge=3, le=7)
    target_minutes: int = Field(ge=120, le=1200)


class PledgeResponse(BaseModel):
    id: int
    pod_id: int
    user_id: int
    week_key: str
    target_sessions: int
    effective_target_sessions: int
    target_minutes: int
    effective_target_minutes: int
    is_prorated: bool
    is_locked: bool
    logged_sessions: int = 0
    logged_minutes: int = 0
    met_pledge: bool = False
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
