from fastapi import FastAPI
from app.routers.checkins import router as checkins_router

app = FastAPI(title="GroupSprint API")

app.include_router(checkins_router)

@app.get("/")
def root():
    return {"message": "GroupSprint API is running"}