
from fastapi import FastAPI

from app.database import Base, engine

# Models
from app.models.campus import Campus
from app.models.checkin import Checkin
from app.models.pod import Pod
from app.models.pod_member import PodMember
from app.models.rescue import Rescue
from app.models.subject import Subject
from app.models.checkin_reaction import CheckinReaction
from app.models.user import User
from app.models.checkin_reaction import CheckinReaction

# Routers
from app.routers.auth import router as auth_router
from app.routers.campuses import router as campuses_router
from app.routers.checkins import router as checkins_router
from app.routers.pods import router as pods_router
from app.routers.subjects import router as subjects_router
from app.routers.rescues import router as rescues_router
from app.routers.reactions import router as reactions_router

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="GroupSprint API",
    description="GroupSprint backend API",
    version="1.0.0",
)

app.include_router(auth_router)
app.include_router(campuses_router)
app.include_router(subjects_router)
app.include_router(pods_router)
app.include_router(rescues_router)
app.include_router(reactions_router)
app.include_router(checkins_router)
app.include_router(rescues_router)
app.include_router(reactions_router)


@app.get("/")
def root():
    return {"message": "GroupSprint API is running"}
