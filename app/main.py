from fastapi import FastAPI

from app.database import Base, engine
from app.models.campus import Campus
from app.models.checkin import Checkin
from app.models.pod import Pod
from app.models.pod_member import PodMember
from app.models.rescue import Rescue
from app.models.subject import Subject
from app.models.user import User

from app.routers.auth import router as auth_router
from app.routers.campuses import router as campuses_router
from app.routers.checkins import router as checkins_router
from app.routers.subjects import router as subjects_router

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="GroupSprint API",
    description="GroupSprint backend API",
    version="1.0.0",
)

app.include_router(auth_router)
app.include_router(campuses_router)
app.include_router(subjects_router)
app.include_router(checkins_router)


@app.get("/")
def root():
    return {"message": "GroupSprint API is running"}
