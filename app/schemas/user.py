from pydantic import BaseModel, Field, ConfigDict


class UserProfile(BaseModel):
    id: int
    name: str
    email: str
    role: str
    campus_id: int | None = None

    model_config = ConfigDict(from_attributes=True)


class UserProfileUpdate(BaseModel):
    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=100
    )