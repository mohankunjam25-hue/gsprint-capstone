from fastapi import FastAPI

from app.database import Base, engine
from app.models.campus import Campus
from app.models.checkin import Checkin  # noqa: F401
from app.models.checkin_reaction import CheckinReaction  # noqa: F401
from app.models.pod import Pod  # noqa: F401
from app.models.pod_member import PodMember  # noqa: F401
from app.models.rescue import Rescue  # noqa: F401
from app.models.rescue_credit import RescueCredit  # noqa: F401
from app.models.subject import Subject  # noqa: F401
from app.models.user import User  # noqa: F401
from app.models.anomaly_flag import AnomalyFlag  # noqa: F401

from app.routers.auth import router as auth_router
from app.routers.campuses import router as campuses_router
from app.routers.checkins import router as checkins_router
from app.routers.pods import router as pods_router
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


app.include_router(auth_router)
app.include_router(campuses_router)
app.include_router(subjects_router)
app.include_router(rescues_router)
app.include_router(reactions_router)
app.include_router(checkins_router)
app.include_router(moderation_router)
app.include_router(cheer_nudges_router)


@app.get("/")
def root():
    return {"message": "GroupSprint API is running"}
