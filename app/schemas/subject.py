from pydantic import BaseModel, ConfigDict, Field


class SubjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    slug: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=255)


class SubjectResponse(BaseModel):
    id: int
    slug: str | None = None
    name: str
    description: str | None = None
    is_active: bool = True

    model_config = ConfigDict(from_attributes=True)


class SubjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=255)
    is_active: bool | None = None
