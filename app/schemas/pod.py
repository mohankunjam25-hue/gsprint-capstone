from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class PodCreate(BaseModel):
    # """Data required to create a study pod."""

    name: str = Field(min_length=3, max_length=100)
    description: str | None = None
    campus_id: int


class PodResponse(BaseModel):
    # """Data returned after creating or viewing a pod."""

    id: int
    name: str
    description: str | None
    invite_code: str
    created_by: int
    campus_id: int
    status: str
    current_streak: int = 0
    best_streak: int = 0
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PodJoin(BaseModel):
    invite_code: str = Field(min_length=8, max_length=8)


class PodMemberSummary(BaseModel):
    user_id: int
    name: str
    role: str
    joined_at: datetime


class PodDetailResponse(PodResponse):
    campus_name: str | None = None
    my_role: str
    member_count: int
    members: list[PodMemberSummary] = []


class PodMemberResponse(BaseModel):
    user_id: int
    role: str
    joined_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PodSingleDetailResponse(PodResponse):
    active_member_count: int
    is_capacity_valid: bool
    members: list[PodMemberResponse]


class PodOwnershipTransfer(BaseModel):
    new_owner_id: int
