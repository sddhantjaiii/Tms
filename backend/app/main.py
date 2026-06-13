from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import get_settings
from app.scheduler import start_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    start_scheduler()
    yield


app = FastAPI(title="Pulse API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[get_settings().FRONTEND_ORIGIN],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/health")
def health():
    return {"status": "ok"}

from app.api import auth
app.include_router(auth.router)

from app.api import users
app.include_router(users.router)

from app.api import projects
app.include_router(projects.router)

from app.api import standups
app.include_router(standups.router)

from app.api import tasks
app.include_router(tasks.router)

from app.api import reviews
app.include_router(reviews.router)

from app.api import dashboard
app.include_router(dashboard.router)

from app.api import audit
app.include_router(audit.router)

from app.api import admin
app.include_router(admin.router)

from app.api import assistant
app.include_router(assistant.router)

from app.api import search
app.include_router(search.router)

from app.api import meetings
app.include_router(meetings.router)

from app.api import integrations
app.include_router(integrations.router)

from app.api import notes
app.include_router(notes.router)

from app.api import talking_points
app.include_router(talking_points.router)

from app.api import chat
app.include_router(chat.router)

from app.api import values
app.include_router(values.router)

from app.api import badges
app.include_router(badges.router)

from app.api import feedback
app.include_router(feedback.router)

from app.api import briefs
app.include_router(briefs.router)

from app.api import rollups
app.include_router(rollups.router)

from app.api import utilization
app.include_router(utilization.router)

from app.api import calendar
app.include_router(calendar.router)

from app.api import goals
app.include_router(goals.router)

from app.api import agent_keys
app.include_router(agent_keys.router)

from app.api import mood
app.include_router(mood.router)

from app.api import review_draft
app.include_router(review_draft.router)

from app.api import notify
app.include_router(notify.router)
