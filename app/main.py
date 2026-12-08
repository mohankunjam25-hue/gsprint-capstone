from fastapi import FastAPI

from app.models.campus import Campus
from app.models.user import User
from app.models.subject import Subject
from app.models.checkin_reaction import CheckinReaction

from app.routers.auth import router as auth_router
from app.routers.campuses import router as campuses_router
from app.routers.subjects import router as subjects_router
from app.routers.rescues import router as rescues_router
from app.routers.reactions import router as reactions_router

app = FastAPI(
    title="GroupSprint API",
    description="GroupSprint backend API",
    version="1.0.0"
)

app.include_router(auth_router)
app.include_router(campuses_router)
app.include_router(subjects_router)
app.include_router(rescues_router)
app.include_router(reactions_router)