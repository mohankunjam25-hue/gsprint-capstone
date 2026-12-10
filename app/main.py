import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine, ensure_schema_columns

# Models
from app.models.anomaly_flag import AnomalyFlag  # noqa: F401
from app.models.campus import Campus  # noqa: F401
from app.models.checkin import Checkin  # noqa: F401
from app.models.checkin_reaction import CheckinReaction  # noqa: F401
from app.models.digest import WeeklyDigest  # noqa: F401
from app.models.general_message import GeneralMessage  # noqa: F401
from app.models.meeting_invite import MeetingInvite  # noqa: F401
from app.models.meeting_message import MeetingMessage  # noqa: F401
from app.models.pledge import WeeklyPledge  # noqa: F401
from app.models.pod import Pod  # noqa: F401
from app.models.pod_meeting import PodMeeting  # noqa: F401
from app.models.pod_member import PodMember  # noqa: F401
from app.models.pod_message import PodMessage  # noqa: F401
from app.models.rescue import Rescue  # noqa: F401
from app.models.rescue_credit import RescueCredit  # noqa: F401
from app.models.streak import PodStreak, PodStreakEvaluation  # noqa: F401
from app.models.subject import Subject  # noqa: F401
from app.models.user import User  # noqa: F401

# Routers
from app.routers.admin import router as admin_router
from app.routers.auth import router as auth_router
from app.routers.campuses import router as campuses_router
from app.routers.checkins import router as checkins_router
from app.routers.cheer_nudges import router as cheer_nudges_router
from app.routers.digest import router as digest_router
from app.routers.leaderboard import router as leaderboard_router
from app.routers.meetings import router as meetings_router
from app.routers.moderation import router as moderation_router
from app.routers.pledges import router as pledges_router
from app.routers.pods import router as pods_router
from app.routers.reactions import router as reactions_router
from app.routers.rescues import router as rescues_router
from app.routers.subjects import router as subjects_router

Base.metadata.create_all(bind=engine)
ensure_schema_columns(engine)

app = FastAPI(
    title="GroupSprint API",
    description="GroupSprint backend API",
    version="1.0.0",
    root_path="/api" if os.getenv("VERCEL") else "",
)

# CORS
extra_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        *extra_origins,
    ],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(campuses_router)
app.include_router(subjects_router)
app.include_router(pods_router)
app.include_router(pledges_router)
app.include_router(rescues_router)
app.include_router(reactions_router)
app.include_router(checkins_router)
app.include_router(moderation_router)
app.include_router(cheer_nudges_router)
app.include_router(meetings_router)
app.include_router(admin_router)
app.include_router(leaderboard_router)
app.include_router(digest_router)


@app.get("/")
def root():
    return {"message": "GroupSprint API is running"}
