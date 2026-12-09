from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class PledgeCreate(BaseModel):
    target_minutes: int = Field(ge=30, le=4200)


class PledgeUpdate(BaseModel):
    target_minutes: int = Field(ge=30, le=4200)


class PledgeResponse(BaseModel):
    id: int
    pod_id: int
    user_id: int
    week_key: str
    target_minutes: int
    effective_target_minutes: int
    is_prorated: bool
    is_locked: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
