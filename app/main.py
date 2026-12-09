from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine

# Models
from app.models.campus import Campus
from app.models.checkin import Checkin
from app.models.pledge import WeeklyPledge
from app.models.pod import Pod
from app.models.pod_member import PodMember
from app.models.rescue import Rescue
from app.models.subject import Subject
from app.models.checkin_reaction import CheckinReaction
from app.models.user import User

# Routers
from app.routers.admin import router as admin_router
from app.routers.auth import router as auth_router
from app.routers.campuses import router as campuses_router
from app.routers.checkins import router as checkins_router
from app.routers.pledges import router as pledges_router
from app.routers.pods import router as pods_router
from app.routers.subjects import router as subjects_router
from app.routers.rescues import router as rescues_router
from app.routers.reactions import router as reactions_router
from app.routers.rescues import router as rescues_router
from app.routers.subjects import router as subjects_router
from app.routers.moderation import router as moderation_router
from app.routers.cheer_nudges import router as cheer_nudges_router

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="GroupSprint API",
    description="GroupSprint backend API",
    version="1.0.0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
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


@app.get("/")
def root():
    return {"message": "GroupSprint API is running"}
