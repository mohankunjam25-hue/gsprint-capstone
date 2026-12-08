from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator


class MeetingCreate(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    meet_link: str = Field(min_length=10, max_length=500)
    pod_id: int | None = None

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Meeting title must be at least 3 characters.")
        return value

    @field_validator("meet_link")
    @classmethod
    def validate_meet_link(cls, value: str) -> str:
        value = value.strip()
        if not (
            value.startswith("https://meet.google.com/")
            or value.startswith("http://meet.google.com/")
        ):
            raise ValueError(
                "Please enter a valid Google Meet URL starting with https://meet.google.com/"
            )
        return value


class MeetingResponse(BaseModel):
    id: int
    pod_id: int | None = None
    created_by: int
    creator_name: str
    title: str
    meet_link: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserSearchResult(BaseModel):
    id: int
    name: str
    email: str


class MeetingInviteCreate(BaseModel):
    invitee_email: str = Field(min_length=3, max_length=255)
    purpose: str = Field(min_length=3, max_length=300)

    @field_validator("invitee_email")
    @classmethod
    def clean_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("purpose")
    @classmethod
    def clean_purpose(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Purpose must be at least 3 characters.")
        return value


class MeetingInviteStatusUpdate(BaseModel):
    status: str = Field(pattern="^(accepted|declined)$")


class MeetingInviteResponse(BaseModel):
    id: int
    meeting_id: int
    meeting_title: str
    meet_link: str
    meeting_is_active: bool
    pod_id: int | None = None
    pod_name: str
    sender_id: int
    sender_name: str
    sender_email: str
    invitee_id: int
    invitee_name: str
    invitee_email: str
    purpose: str
    status: str
    gmail_compose_url: str = ""
    email_sent: bool = False
    created_at: datetime


class GmailInviteResult(BaseModel):
    invitee_email: str
    purpose: str
    gmail_compose_url: str
    email_sent: bool
    registered_in_app: bool


class MeetingMessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=1000)

    @field_validator("content")
    @classmethod
    def clean_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message cannot be empty.")
        return value


class MeetingMessageResponse(BaseModel):
    id: int
    meeting_id: int
    sender_id: int
    sender_name: str
    sender_email: str
    content: str
    created_at: datetime


class PodMessageResponse(BaseModel):
    id: int
    pod_id: int
    sender_id: int
    sender_name: str
    sender_email: str
    content: str
    created_at: datetime


class GeneralMessageResponse(BaseModel):
    id: int
    sender_id: int
    sender_name: str
    sender_email: str
    content: str
    created_at: datetime
