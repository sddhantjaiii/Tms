from contextlib import asynccontextmanager
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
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

# --- AI / AWS Bedrock error handling -----------------------------------------
# Every AI feature (brief, copilot/chat, transcript ingest, utilization, rollup,
# recognition-detect, review-draft, embeddings) calls AWS Bedrock via
# strands/botocore. When the SSO token expires botocore raises
# LoginRefreshRequired (a subclass of BotoCoreError); access/throttle issues
# raise ClientError. Without these handlers those bubble up as opaque 500s.
# We return a clean 503 with an actionable message instead.
_AI_UNAVAILABLE = (
    "AI is temporarily unavailable. The AWS session may need re-authentication "
    "(run 'aws sso login')."
)


@app.exception_handler(BotoCoreError)
async def _botocore_exc_handler(request, exc):
    # Covers LoginRefreshRequired (expired SSO token) and every other
    # BotoCoreError subclass (connection/endpoint/credential failures).
    return JSONResponse(status_code=503, content={"detail": _AI_UNAVAILABLE})


@app.exception_handler(ClientError)
async def _client_error_handler(request, exc):
    code = (exc.response or {}).get("Error", {}).get("Code", "")
    if code in ("ThrottlingException", "TooManyRequestsException"):
        detail = "AI is busy right now (rate limited) — please retry in a moment."
    elif code in (
        "AccessDeniedException",
        "UnrecognizedClientException",
        "ExpiredTokenException",
    ):
        detail = "AI access was denied — check AWS credentials/permissions."
    else:
        detail = _AI_UNAVAILABLE
    return JSONResponse(status_code=503, content={"detail": detail})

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
