# Phase 1 — Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Split Pulse into `frontend/` (Next.js, UI only) + `backend/` (FastAPI + SQLAlchemy/Alembic + Strands Agents) with JWT cookie auth, all CRUD + RBAC ported to FastAPI, the frontend rewired through an `/api` proxy, and the whole thing running end-to-end on local Docker against Neon.

**Architecture:** The Next.js app moves to `frontend/` and loses all DB/auth/AI code; every read goes through a typed server-side API client and every mutation through thin server-action proxies (forms keep working unchanged). A new FastAPI app in `backend/` owns the schema (Alembic baseline matching the current Drizzle schema), JWT httpOnly-cookie auth (bcrypt-compatible with existing bcryptjs hashes), subtree RBAC, all endpoints, and the two existing AI features (transcript extraction, weekly digest) re-implemented on Strands Agents with boto3 IAM credentials.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy 2.0, Alembic, psycopg3, PyJWT, bcrypt, strands-agents + boto3 (Bedrock), openpyxl, pytest; Next.js 15 (existing), docker-compose; Neon Postgres (+ a local pgvector Postgres for tests only).

**Spec:** `docs/superpowers/specs/2026-06-12-pulse-agent-platform-design.md` (Phase 1 row of §5).

---

## Reference: current → new responsibility map

| Today (Next.js) | After Phase 1 |
|---|---|
| `src/db/schema.ts` + `drizzle/` | `backend/app/db/models.py` + `backend/alembic/versions/0001_baseline.py` |
| `src/auth.ts`, `src/auth.config.ts`, NextAuth | `backend/app/api/auth.py` + `backend/app/core/security.py` (JWT cookie `pulse_session`) |
| `src/lib/rbac.ts` | `backend/app/core/rbac.py` |
| `src/lib/audit.ts` | `backend/app/services/audit.py` |
| `src/app/actions.ts`, `admin-actions.ts`, `ai-actions.ts` (DB logic) | FastAPI routers; the action files become fetch proxies |
| `src/lib/ai.ts` (Vercel AI SDK → Bedrock) | `backend/app/agents/extraction.py`, `digest.py` (Strands + boto3) |
| `src/lib/graph.ts` `vttToText` | `backend/app/services/vtt.py` (Graph fetch itself returns in Phase 2) |
| `src/app/api/export/tracker/route.ts` (xlsx) | `GET /api/reviews/export` (openpyxl) |
| `scripts/seed.ts` | `backend/app/db/seed.py` |

## Reference: API surface (used by Tasks 8–18 and the frontend tasks)

All routes are prefixed `/api`. Auth = `pulse_session` cookie unless noted.

| Method & path | Who | Purpose |
|---|---|---|
| `POST /api/auth/login` `{email,password}` | public | verify, set cookie, return `MeResponse` |
| `POST /api/auth/logout` | any | clear cookie |
| `GET /api/me` | any | `MeResponse` = `{user, isManager, pendingProposals}` |
| `POST /api/me/password` `{currentPassword,newPassword}` | any | change own password |
| `GET /api/users` | any | visible active+inactive users with manager/project |
| `GET /api/users/{id}` | canView | one user + `canManage` flag |
| `GET /api/projects` | any | all projects (for selects) |
| `POST /api/admin/users` / `PATCH /api/admin/users/{id}` | admin | create / partial-update (cycle check, self-demote guard) |
| `POST /api/admin/projects` / `DELETE /api/admin/projects/{id}` | admin | manage projects |
| `GET /api/standups?from=&to=` | any | visible-scoped standups (joined user name) |
| `PUT /api/standups` | self or manager-of target | upsert by (userId,date,kind) |
| `GET /api/tasks?month=&userId=` | any (scoped) | visible-scoped tasks |
| `POST /api/tasks` | self or manager-of target | create |
| `PATCH /api/tasks/{id}` | self or manager | update fields |
| `PATCH /api/tasks/{id}/comment` | manager only | managerComments |
| `DELETE /api/tasks/{id}` | self or manager | delete |
| `GET /api/reviews?month=&userId=` | any (scoped) | monthly reviews + user info |
| `PUT /api/reviews` | manager-of target | upsert by (userId,month) |
| `POST /api/reviews/copy` `{month}` | manager | copy structure from prev month |
| `GET /api/reviews/export?month=` | any (scoped) | xlsx download |
| `GET /api/dashboard?month=` | any (scoped) | stats, trend, blockers, today-standups, recent audit |
| `GET /api/audit?limit=` | manager | activity log |
| `POST /api/assistant/transcripts` (multipart: rawText/file/kind/meetingDate/subject) | manager | paste/upload → extract → proposals |
| `GET /api/assistant/transcripts?limit=` | manager | recent transcripts + proposal counts |
| `GET /api/assistant/teams?days=` | manager | Phase 1: `{items: [], error: "<not enabled message>"}` |
| `GET /api/assistant/proposals?status=` | manager | scoped proposals (subtree ∪ own-upload unassigned) |
| `POST /api/assistant/proposals/{id}/approve` / `.../reject` | see body | port of approve/reject |
| `POST /api/assistant/proposals/{id}/reassign` `{userId}` | manager | reassign |
| `POST /api/assistant/transcripts/{id}/approve-all` | manager | approve all pending assigned |
| `POST /api/assistant/digest` | manager | weekly digest text |
| `GET /api/health` | public | `{"status":"ok"}` |

Test org fixture used everywhere (mirrors the real org; see Task 6):
`priti` (CEO, top) ← `satish` ← `siddhant` (admin) ← {`shivam`, `saket`}, plus `paras` ← `siddhant`. Passwords: `pw-<firstname>` (e.g. `pw-saket`).

---

### Task 1: Commit baseline & restructure into `frontend/`

**Files:**
- Move: everything app-related → `frontend/` (`src/`, `package.json`, `package-lock.json`, `next.config.ts`, `tsconfig.json`, `tailwind.config.ts`, `postcss.config.js`, `next-env.d.ts`, `scripts/`, `drizzle/`, `drizzle.config.ts`, `.env.example`)
- Keep at root: `docs/`, `.gitignore`, `README.md`, `IT_Performance_Tracker_With_History 1.xlsx`, `.env`

- [ ] **Step 1: Commit the current working tree as the baseline**

```bash
cd "/Users/siddhant/Claude/Projects/Team management/pulse"
git status --short | head -30   # confirm .env, node_modules, .next are NOT listed (gitignored)
git add -A
git commit -m "chore: baseline — current Next.js app before monorepo split"
```
If `.env` appears in `git status`, add it to `.gitignore` first.

- [ ] **Step 2: Move the app into `frontend/`**

```bash
mkdir frontend
git mv src public frontend/ 2>/dev/null; git mv src frontend/ 2>/dev/null || true
for f in package.json package-lock.json next.config.ts tsconfig.json tailwind.config.ts postcss.config.js next-env.d.ts drizzle.config.ts .env.example admin-after-save.yml; do
  [ -e "$f" ] && git mv "$f" frontend/;
done
git mv scripts frontend/scripts
git mv drizzle frontend/drizzle
cp .env frontend/.env          # untracked; Next.js reads it from its own cwd
mv node_modules frontend/node_modules 2>/dev/null || true
mv .next frontend/.next 2>/dev/null || true
mv tsconfig.tsbuildinfo frontend/ 2>/dev/null || true
```

- [ ] **Step 3: Verify the app still runs**

```bash
cd frontend && npm run dev
```
Expected: app serves on http://localhost:3000, login works. Stop it after checking.

- [ ] **Step 4: Add a root `.gitignore` entry set and commit**

Append to root `.gitignore` (if not already covered): `frontend/node_modules/`, `frontend/.next/`, `frontend/.env`, `backend/.venv/`, `backend/__pycache__/`, `**/__pycache__/`, `backend/.pytest_cache/`, `.env`.

```bash
git add -A && git commit -m "chore: move Next.js app into frontend/"
```

---

### Task 2: Backend scaffold + health endpoint

**Files:**
- Create: `backend/requirements.txt`, `backend/requirements-dev.txt`, `backend/app/__init__.py`, `backend/app/main.py`, `backend/pytest.ini`
- Test: `backend/tests/test_health.py`, `backend/tests/__init__.py`

- [ ] **Step 1: Create the Python project**

`backend/requirements.txt`:
```
fastapi>=0.115
uvicorn[standard]>=0.32
sqlalchemy>=2.0.36
alembic>=1.14
psycopg[binary]>=3.2
pydantic>=2.9
pydantic-settings>=2.6
PyJWT>=2.10
bcrypt>=4.2
boto3>=1.35
strands-agents>=1.0
openpyxl>=3.1
python-multipart>=0.0.18
```

`backend/requirements-dev.txt`:
```
-r requirements.txt
pytest>=8.3
httpx>=0.28
```

`backend/pytest.ini`:
```ini
[pytest]
testpaths = tests
markers =
    bedrock: integration tests that call AWS Bedrock (skipped without creds)
```

```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
```

- [ ] **Step 2: Write the failing test**

`backend/tests/test_health.py`:
```python
from fastapi.testclient import TestClient
from app.main import app

def test_health():
    client = TestClient(app)
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}
```

- [ ] **Step 3: Run it — expect import failure**

Run: `cd backend && .venv/bin/pytest tests/test_health.py -v`
Expected: FAIL (`ModuleNotFoundError: app.main`)

- [ ] **Step 4: Implement `app/main.py`**

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Pulse API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/health")
def health():
    return {"status": "ok"}
```
Create empty `backend/app/__init__.py` and `backend/tests/__init__.py`.

- [ ] **Step 5: Run test — expect pass, then commit**

Run: `.venv/bin/pytest tests/test_health.py -v` → PASS
```bash
git add backend && git commit -m "feat(backend): FastAPI scaffold with /api/health"
```

---

### Task 3: Settings & DB session

**Files:**
- Create: `backend/app/core/__init__.py`, `backend/app/core/config.py`, `backend/app/db/__init__.py`, `backend/app/db/base.py`
- Test: `backend/tests/test_config.py`

- [ ] **Step 1: Write the failing test**

`backend/tests/test_config.py`:
```python
from app.core.config import Settings

def test_database_url_is_normalized_to_psycopg():
    s = Settings(DATABASE_URL="postgresql://u:p@host/db?sslmode=require", AUTH_SECRET="x")
    assert s.sqlalchemy_url.startswith("postgresql+psycopg://")
    assert "sslmode=require" in s.sqlalchemy_url

def test_postgres_scheme_also_normalized():
    s = Settings(DATABASE_URL="postgres://u:p@host/db", AUTH_SECRET="x")
    assert s.sqlalchemy_url.startswith("postgresql+psycopg://")
```

- [ ] **Step 2: Run — expect fail** (`ModuleNotFoundError`)

- [ ] **Step 3: Implement**

`backend/app/core/config.py`:
```python
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # backend owns its own .env (backend/.env); frontend has a separate one
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    DATABASE_URL: str
    AUTH_SECRET: str
    AWS_REGION: str = "ap-southeast-1"
    BEDROCK_MODEL_ID: str = "global.anthropic.claude-sonnet-4-5-20250929-v1:0"
    APP_TIMEZONE: str = "Asia/Kolkata"
    FRONTEND_ORIGIN: str = "http://localhost:3000"  # CORS
    COOKIE_SECURE: bool = False  # set true behind HTTPS in prod
    SESSION_TTL_DAYS: int = 7

    @property
    def sqlalchemy_url(self) -> str:
        url = self.DATABASE_URL
        for prefix in ("postgresql://", "postgres://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url

@lru_cache
def get_settings() -> Settings:
    return Settings()
```

`backend/app/db/base.py`:
```python
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from app.core.config import get_settings

class Base(DeclarativeBase):
    pass

engine = create_engine(get_settings().sqlalchemy_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
```
(Note: `tests/test_config.py` constructs `Settings` directly so it never touches `.env` or the engine.)

Also in this task: create `backend/.env` (gitignored) with `DATABASE_URL` (Neon), `AUTH_SECRET`, AWS vars, and update `app/main.py` CORS to `allow_origins=[get_settings().FRONTEND_ORIGIN]`.

- [ ] **Step 4: Run tests — pass. Commit** `feat(backend): settings + db session`

---

### Task 4: SQLAlchemy models (exact port of `schema.ts`)

**Files:**
- Create: `backend/app/db/models.py`
- Test: `backend/tests/test_models.py`

- [ ] **Step 1: Write the failing test**

`backend/tests/test_models.py`:
```python
from app.db import models

def test_tables_and_key_columns_exist():
    t = models.Base.metadata.tables
    assert set(t) >= {
        "users", "projects", "monthly_reviews", "tasks",
        "standups", "transcripts", "ai_proposals", "audit_log",
    }
    users = t["users"]
    assert users.c.manager_id is not None
    assert users.c.allocation_pct.default.arg == 100
    standups = t["standups"]
    names = {c.name for c in standups.columns}
    assert {"user_id", "date", "kind", "yesterday", "today", "blockers", "source"} <= names
```

- [ ] **Step 2: Run — expect fail**

- [ ] **Step 3: Implement `backend/app/db/models.py`** (column names/types/defaults match Drizzle exactly; Drizzle `timestamp` = timezone-naive)

```python
import uuid
from datetime import datetime, date
from sqlalchemy import (
    Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, Text,
    UniqueConstraint, text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base


def uuid_pk():
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
                         server_default=text("gen_random_uuid()"))


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False)
    password_hash: Mapped[str | None] = mapped_column(Text)
    image: Mapped[str | None] = mapped_column(Text)
    role_title: Mapped[str] = mapped_column(Text, nullable=False, default="Team Member",
                                            server_default="Team Member")
    manager_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    is_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False,
                                           server_default=text("false"))
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True,
                                         server_default=text("true"))
    allocation_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=100,
                                                server_default=text("100"))
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=datetime.utcnow,
                                                 server_default=text("now()"))
    manager: Mapped["User | None"] = relationship(remote_side="User.id", foreign_keys=[manager_id])
    project: Mapped["Project | None"] = relationship()
    __table_args__ = (UniqueConstraint("email", name="users_email_idx"),)


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="Active",
                                        server_default="Active")
    owner_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=datetime.utcnow,
                                                 server_default=text("now()"))


class MonthlyReview(Base):
    __tablename__ = "monthly_reviews"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    month: Mapped[date] = mapped_column(Date, nullable=False)
    project: Mapped[str | None] = mapped_column(Text)
    core_tasks: Mapped[str | None] = mapped_column(Text)
    allocation_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=100,
                                                server_default=text("100"))
    status: Mapped[str] = mapped_column(Text, nullable=False, default="On Track",
                                        server_default="On Track")
    tasks_planned: Mapped[int] = mapped_column(Integer, nullable=False, default=0,
                                               server_default=text("0"))
    tasks_completed: Mapped[int] = mapped_column(Integer, nullable=False, default=0,
                                                 server_default=text("0"))
    perf_score: Mapped[float | None] = mapped_column(Numeric(3, 1))
    remarks: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=datetime.utcnow,
                                                 server_default=text("now()"))
    user: Mapped[User] = relationship()
    __table_args__ = (UniqueConstraint("user_id", "month", name="monthly_user_month_idx"),)


class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL"))
    month: Mapped[date] = mapped_column(Date, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="Not Started",
                                        server_default="Not Started")
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    percent_complete: Mapped[int] = mapped_column(Integer, nullable=False, default=0,
                                                  server_default=text("0"))
    weekly_update: Mapped[str | None] = mapped_column(Text)
    blockers: Mapped[str | None] = mapped_column(Text)
    manager_comments: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=datetime.utcnow,
                                                 server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=datetime.utcnow,
                                                 server_default=text("now()"))
    user: Mapped[User] = relationship()
    project: Mapped[Project | None] = relationship()
    __table_args__ = (Index("tasks_user_month_idx", "user_id", "month"),)


class Standup(Base):
    __tablename__ = "standups"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)  # morning | evening
    yesterday: Mapped[str | None] = mapped_column(Text)
    today: Mapped[str | None] = mapped_column(Text)
    blockers: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text, nullable=False, default="manual",
                                        server_default="manual")
    transcript_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=datetime.utcnow,
                                                 server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=datetime.utcnow,
                                                 server_default=text("now()"))
    user: Mapped[User] = relationship()
    __table_args__ = (UniqueConstraint("user_id", "date", "kind",
                                       name="standup_user_date_kind_idx"),)


class Transcript(Base):
    __tablename__ = "transcripts"
    id: Mapped[uuid.UUID] = uuid_pk()
    uploader_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    meeting_subject: Mapped[str | None] = mapped_column(Text)
    meeting_date: Mapped[date] = mapped_column(Date, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False, default="morning",
                                      server_default="morning")
    source: Mapped[str] = mapped_column(Text, nullable=False, default="paste",
                                        server_default="paste")
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=datetime.utcnow,
                                                 server_default=text("now()"))


class AiProposal(Base):
    __tablename__ = "ai_proposals"
    id: Mapped[uuid.UUID] = uuid_pk()
    transcript_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("transcripts.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(Text, nullable=False)  # standup | task_update | new_task
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending",
                                        server_default="pending")
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=datetime.utcnow,
                                                 server_default=text("now()"))
    transcript: Mapped[Transcript] = relationship()
    user: Mapped[User | None] = relationship()
    __table_args__ = (Index("proposals_status_idx", "status"),)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[uuid.UUID] = uuid_pk()
    actor_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    actor_name: Mapped[str | None] = mapped_column(Text)
    via_ai: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False,
                                         server_default=text("false"))
    action: Mapped[str] = mapped_column(Text, nullable=False)
    entity: Mapped[str] = mapped_column(Text, nullable=False)
    entity_id: Mapped[str | None] = mapped_column(Text)
    detail: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=datetime.utcnow,
                                                 server_default=text("now()"))
    __table_args__ = (Index("audit_created_idx", "created_at"),)


MONTHLY_STATUSES = ["On Track", "Delayed", "At Risk", "Completed", "Not Started"]
TASK_STATUSES = ["Not Started", "In Progress", "Blocked", "Done"]
```
Also create `backend/app/db/__init__.py` exporting nothing (keep imports explicit).

- [ ] **Step 4: Run tests — pass. Commit** `feat(backend): SQLAlchemy models matching Drizzle schema`

---

### Task 5: Alembic baseline + pgvector migration

**Files:**
- Create: `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/script.py.mako` (via `alembic init`), `backend/alembic/versions/0001_baseline.py`, `backend/alembic/versions/0002_pgvector.py`

- [ ] **Step 1: Init alembic and wire it to our metadata**

```bash
cd backend && .venv/bin/alembic init alembic
```
Edit `backend/alembic/env.py` — replace the config section with:
```python
from app.core.config import get_settings
from app.db.base import Base
from app.db import models  # noqa: F401  (registers tables)

config = context.config
config.set_main_option("sqlalchemy.url", get_settings().sqlalchemy_url)
target_metadata = Base.metadata
```
(keep the rest of the generated file as-is).

- [ ] **Step 2: Start a scratch DB, then generate the baseline from the models** (autogenerate diffs models against a live database — it must be empty and running first)

```bash
docker run -d --name pulse-mig-check -e POSTGRES_PASSWORD=test -p 5433:5432 pgvector/pgvector:pg16
sleep 3
export DATABASE_URL=postgresql://postgres:test@localhost:5433/postgres AUTH_SECRET=x
.venv/bin/alembic revision --autogenerate -m "baseline"
```
Open the generated file in `alembic/versions/`; verify it creates exactly the 8 tables with the indexes/constraints from Task 4 and nothing else (keep alembic's hash filename).

- [ ] **Step 3: Add the pgvector migration**

```bash
.venv/bin/alembic revision -m "enable pgvector"
```
Edit it:
```python
def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

def downgrade() -> None:
    pass  # extension shared; never drop
```

- [ ] **Step 4: Verify against the scratch DB and document the Neon stamp**

```bash
.venv/bin/alembic upgrade head     # same exported DATABASE_URL as Step 2
docker rm -f pulse-mig-check
unset DATABASE_URL AUTH_SECRET
```
Expected: both migrations apply cleanly.

Add to root `README.md` (new "Backend" section): for the EXISTING Neon database (tables already created by Drizzle), run `alembic stamp <baseline-revision-id>` then `alembic upgrade head` (applies only pgvector). Fresh databases run `alembic upgrade head` directly.

- [ ] **Step 5: Commit** `feat(backend): alembic baseline + pgvector migration`

---

### Task 6: Test infrastructure (DB fixtures + org fixture)

**Files:**
- Create: `backend/tests/conftest.py`, `docker-compose.yml` (root, test-db service only for now)

- [ ] **Step 1: Add the test database service**

Root `docker-compose.yml`:
```yaml
services:
  db-test:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_PASSWORD: test
    ports:
      - "5433:5432"
    profiles: ["test"]
```
Run: `docker compose --profile test up -d db-test`

- [ ] **Step 2: Write `backend/tests/conftest.py`**

```python
import os
import subprocess
import uuid as uuidlib
from datetime import date

import bcrypt as bcrypt_lib
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

TEST_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://postgres:test@localhost:5433/postgres"
)
os.environ["DATABASE_URL"] = TEST_URL
os.environ["AUTH_SECRET"] = "test-secret"

from app.db.base import Base  # noqa: E402
from app.db import models  # noqa: E402


@pytest.fixture(scope="session")
def engine():
    eng = create_engine(TEST_URL)
    with eng.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine):
    conn = engine.connect()
    tx = conn.begin()
    Session = sessionmaker(bind=conn)
    session = Session()
    yield session
    session.close()
    tx.rollback()
    conn.close()


def _hash(pw: str) -> str:
    return bcrypt_lib.hashpw(pw.encode(), bcrypt_lib.gensalt(rounds=4)).decode()


@pytest.fixture
def org(db):
    """priti <- satish <- siddhant <- {shivam, saket, paras}.
    siddhant is intentionally NOT admin here — tests flip is_admin when needed."""
    users = {}
    def mk(name, manager=None, admin=False):
        u = models.User(
            name=name.capitalize(), email=f"{name}@klypup.com",
            password_hash=_hash(f"pw-{name}"), is_admin=admin,
            manager_id=users[manager].id if manager else None,
        )
        db.add(u); db.flush()
        users[name] = u
        return u
    mk("priti"); mk("satish", "priti"); mk("siddhant", "satish", admin=False)
    mk("shivam", "siddhant"); mk("saket", "siddhant"); mk("paras", "siddhant")
    db.commit()
    return users


@pytest.fixture
def client(db):
    from app.main import app
    from app.core.deps import get_db

    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def login(client, name: str):
    res = client.post("/api/auth/login",
                      json={"email": f"{name}@klypup.com", "password": f"pw-{name}"})
    assert res.status_code == 200, res.text
    return client
```
Note: `siddhant` is deliberately NOT admin in the fixture so RBAC tests exercise the manager path; a separate `admin` flag test flips it when needed. `app.core.deps.get_db` doesn't exist yet — Task 8 creates it; until then conftest import inside `client` fixture defers the failure.

- [ ] **Step 3: Run the whole suite to confirm nothing broke**

Run: `.venv/bin/pytest -v` → existing tests PASS (fixtures unused so far).

- [ ] **Step 4: Commit** `test(backend): pg test container + org fixture`

---

### Task 7: Security core (bcrypt compat + JWT)

**Files:**
- Create: `backend/app/core/security.py`
- Test: `backend/tests/test_security.py`

- [ ] **Step 1: Write the failing test**

```python
from datetime import timedelta
import pytest
from app.core import security

# generated by bcryptjs ("ChangeMe123!", 10 rounds) — must verify cross-library.
# Generate the real value FIRST (see the command below) and paste it here:
BCRYPTJS_HASH = "PASTE_OUTPUT_OF_BCRYPTJS_COMMAND_HERE"

def test_verify_password_roundtrip():
    h = security.hash_password("s3cret-pw")
    assert security.verify_password("s3cret-pw", h)
    assert not security.verify_password("wrong", h)

def test_jwt_roundtrip():
    token = security.create_session_token("user-123")
    assert security.decode_session_token(token) == "user-123"

def test_jwt_expired():
    token = security.create_session_token("user-123", ttl=timedelta(seconds=-1))
    assert security.decode_session_token(token) is None
```
**Replace `BCRYPTJS_HASH`:** before running, generate a real hash with the existing JS tooling and a cross-check test:
```bash
cd ../frontend && node -e "const b=require('bcryptjs'); console.log(b.hashSync('ChangeMe123!', 10))"
```
Paste the output into the test and add:
```python
def test_bcryptjs_hash_verifies():
    assert security.verify_password("ChangeMe123!", BCRYPTJS_HASH)
```

- [ ] **Step 2: Run — expect fail** (`ModuleNotFoundError: app.core.security`)

- [ ] **Step 3: Implement `backend/app/core/security.py`**

```python
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from app.core.config import get_settings

COOKIE_NAME = "pulse_session"


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=10)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        return False


def create_session_token(user_id: str, ttl: timedelta | None = None) -> str:
    s = get_settings()
    exp = datetime.now(timezone.utc) + (ttl or timedelta(days=s.SESSION_TTL_DAYS))
    return jwt.encode({"sub": user_id, "exp": exp}, s.AUTH_SECRET, algorithm="HS256")


def decode_session_token(token: str) -> str | None:
    try:
        payload = jwt.decode(token, get_settings().AUTH_SECRET, algorithms=["HS256"])
        return str(payload["sub"])
    except jwt.PyJWTError:
        return None
```

- [ ] **Step 4: Run — pass. Commit** `feat(backend): bcrypt + JWT session core`

---

### Task 8: Auth API + request deps

**Files:**
- Create: `backend/app/core/deps.py`, `backend/app/api/__init__.py`, `backend/app/api/auth.py`, `backend/app/schemas.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_auth.py`

- [ ] **Step 1: Write the failing tests**

`backend/tests/test_auth.py`:
```python
from tests.conftest import login

def test_login_sets_cookie_and_me_works(client, org):
    res = client.post("/api/auth/login",
                      json={"email": "saket@klypup.com", "password": "pw-saket"})
    assert res.status_code == 200
    assert "pulse_session" in res.cookies
    me = client.get("/api/me").json()
    assert me["user"]["name"] == "Saket"
    assert me["isManager"] is False

def test_bad_password_401(client, org):
    res = client.post("/api/auth/login",
                      json={"email": "saket@klypup.com", "password": "nope"})
    assert res.status_code == 401

def test_inactive_user_rejected(client, org, db):
    org["saket"].active = False
    db.commit()
    res = client.post("/api/auth/login",
                      json={"email": "saket@klypup.com", "password": "pw-saket"})
    assert res.status_code == 401

def test_me_requires_auth(client, org):
    assert client.get("/api/me").status_code == 401

def test_change_own_password(client, org):
    login(client, "saket")
    res = client.post("/api/me/password",
                      json={"currentPassword": "pw-saket", "newPassword": "longenough1"})
    assert res.status_code == 200
    client.post("/api/auth/logout")
    ok = client.post("/api/auth/login",
                     json={"email": "saket@klypup.com", "password": "longenough1"})
    assert ok.status_code == 200

def test_change_password_wrong_current_400(client, org):
    login(client, "saket")
    res = client.post("/api/me/password",
                      json={"currentPassword": "wrong", "newPassword": "longenough1"})
    assert res.status_code == 400
```

- [ ] **Step 2: Run — expect fail**

- [ ] **Step 3: Implement**

`backend/app/core/deps.py`:
```python
import uuid
from typing import Generator
from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.security import COOKIE_NAME, decode_session_token
from app.db.base import SessionLocal
from app.db.models import User


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(
    db: Session = Depends(get_db),
    pulse_session: str | None = Cookie(default=None, alias=COOKIE_NAME),
) -> User:
    if not pulse_session:
        raise HTTPException(401, "Not signed in")
    user_id = decode_session_token(pulse_session)
    if not user_id:
        raise HTTPException(401, "Session expired")
    try:
        uid = uuid.UUID(user_id)
    except ValueError:
        raise HTTPException(401, "Session invalid")
    user = db.get(User, uid)
    if not user or not user.active:
        raise HTTPException(401, "Account unavailable")
    return user


def require_admin(me: User = Depends(get_current_user)) -> User:
    if not me.is_admin:
        raise HTTPException(403, "Admin access required")
    return me
```

`backend/app/schemas.py` (shared response models; extended by later tasks):
```python
import uuid
from datetime import date, datetime
from pydantic import BaseModel, ConfigDict


class APIModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class UserOut(APIModel):
    id: uuid.UUID
    name: str
    email: str
    image: str | None = None
    roleTitle: str
    managerId: uuid.UUID | None = None
    isAdmin: bool
    active: bool
    allocationPct: int
    projectId: uuid.UUID | None = None

    @classmethod
    def from_user(cls, u):
        return cls(id=u.id, name=u.name, email=u.email, image=u.image,
                   roleTitle=u.role_title, managerId=u.manager_id, isAdmin=u.is_admin,
                   active=u.active, allocationPct=u.allocation_pct, projectId=u.project_id)


class MeResponse(APIModel):
    user: UserOut
    isManager: bool
    pendingProposals: int
```

`backend/app/api/auth.py`:
```python
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_current_user, get_db
from app.core.rbac import is_manager, visible_user_ids  # Task 9
from app.core.security import (COOKIE_NAME, create_session_token,
                               hash_password, verify_password)
from app.db.models import AiProposal, User
from app.schemas import MeResponse, UserOut
from app.services.audit import log_audit  # Task 15 creates; stub now if needed

router = APIRouter(prefix="/api", tags=["auth"])


class LoginIn(BaseModel):
    email: str
    password: str


class PasswordIn(BaseModel):
    currentPassword: str
    newPassword: str


def _set_cookie(response: Response, token: str):
    s = get_settings()
    response.set_cookie(COOKIE_NAME, token, httponly=True, samesite="lax",
                        secure=s.COOKIE_SECURE, max_age=s.SESSION_TTL_DAYS * 86400, path="/")


def _me_payload(db: Session, me: User) -> MeResponse:
    ids = visible_user_ids(db, me)
    manager = is_manager(db, me)
    pending = 0
    if manager:
        q = select(func.count()).select_from(AiProposal).where(AiProposal.status == "pending")
        if not me.is_admin:
            q = q.where(AiProposal.user_id.in_(ids))
        pending = db.execute(q).scalar_one()
    return MeResponse(user=UserOut.from_user(me), isManager=manager, pendingProposals=pending)


@router.post("/auth/login")
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)) -> MeResponse:
    email = body.email.lower().strip()
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if not user or not user.password_hash or not user.active \
            or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    _set_cookie(response, create_session_token(str(user.id)))
    return _me_payload(db, user)


@router.post("/auth/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"ok": True}


@router.get("/me")
def me(db: Session = Depends(get_db), me: User = Depends(get_current_user)) -> MeResponse:
    return _me_payload(db, me)


@router.post("/me/password")
def change_password(body: PasswordIn, db: Session = Depends(get_db),
                    me: User = Depends(get_current_user)):
    if len(body.newPassword) < 8:
        raise HTTPException(400, "New password must be at least 8 characters")
    if not me.password_hash or not verify_password(body.currentPassword, me.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    me.password_hash = hash_password(body.newPassword)
    db.commit()
    log_audit(db, actor=me, action="user.password_change", entity="user", entity_id=str(me.id))
    return {"ok": True}
```
In `app/main.py` add:
```python
from app.api import auth
app.include_router(auth.router)
```
If Task 9/15 modules don't exist yet, create minimal stubs now so imports resolve (they are fully implemented in their own tasks):
`backend/app/core/rbac.py` stub: `def visible_user_ids(db, me): return [me.id]` / `def is_manager(db, me): return me.is_admin`;
`backend/app/services/audit.py` stub: `def log_audit(db, **kw): pass` (+ empty `backend/app/services/__init__.py`).

- [ ] **Step 4: Run — pass. Commit** `feat(backend): JWT cookie auth (login/logout/me/password)`

---

### Task 9: RBAC core (recursive subtree)

**Files:**
- Modify: `backend/app/core/rbac.py` (replace stub)
- Test: `backend/tests/test_rbac.py`

- [ ] **Step 1: Write the failing tests**

```python
from app.core import rbac

def test_saket_sees_only_himself(db, org):
    ids = rbac.visible_user_ids(db, org["saket"])
    assert ids == [org["saket"].id]

def test_siddhant_sees_his_subtree(db, org):
    ids = set(rbac.visible_user_ids(db, org["siddhant"]))
    assert ids == {org[n].id for n in ["siddhant", "shivam", "saket", "paras"]}

def test_priti_sees_everyone(db, org):
    assert len(rbac.visible_user_ids(db, org["priti"])) == 6

def test_admin_sees_everyone_regardless_of_chain(db, org):
    org["saket"].is_admin = True
    db.commit()
    assert len(rbac.visible_user_ids(db, org["saket"])) == 6

def test_can_manage_excludes_self_and_upward(db, org):
    assert rbac.can_manage(db, org["siddhant"], org["saket"].id)
    assert not rbac.can_manage(db, org["siddhant"], org["siddhant"].id)
    assert not rbac.can_manage(db, org["saket"], org["siddhant"].id)
    assert not rbac.can_manage(db, org["saket"], org["shivam"].id)  # sideways

def test_is_manager(db, org):
    assert rbac.is_manager(db, org["siddhant"])
    assert not rbac.is_manager(db, org["saket"])
```

- [ ] **Step 2: Run — `test_saket_sees_only_himself` may pass on the stub; the rest FAIL**

- [ ] **Step 3: Implement `backend/app/core/rbac.py`** (replaces stub; port of `rbac.ts`)

```python
import uuid
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from app.db.models import User

SUBTREE_SQL = text("""
    WITH RECURSIVE subtree AS (
        SELECT id FROM users WHERE id = :root
        UNION ALL
        SELECT u.id FROM users u JOIN subtree s ON u.manager_id = s.id
    )
    SELECT id FROM subtree
""")


def visible_user_ids(db: Session, me: User) -> list[uuid.UUID]:
    if me.is_admin:
        return list(db.execute(select(User.id)).scalars())
    return list(db.execute(SUBTREE_SQL, {"root": str(me.id)}).scalars())


def can_view(db: Session, me: User, target_id: uuid.UUID) -> bool:
    if me.is_admin or me.id == target_id:
        return True
    return target_id in set(visible_user_ids(db, me))


def can_manage(db: Session, me: User, target_id: uuid.UUID) -> bool:
    if me.is_admin:
        return True
    if me.id == target_id:
        return False
    return target_id in set(visible_user_ids(db, me))


def is_manager(db: Session, me: User) -> bool:
    if me.is_admin:
        return True
    return len(visible_user_ids(db, me)) > 1
```

- [ ] **Step 4: Run all tests — pass. Commit** `feat(backend): subtree RBAC`

---

### Task 10: Audit service + users/projects routers

**Files:**
- Modify: `backend/app/services/audit.py` (replace stub), `backend/app/main.py`
- Create: `backend/app/api/users.py`, `backend/app/api/projects.py`
- Test: `backend/tests/test_users.py`

- [ ] **Step 1: Write the failing tests**

```python
from tests.conftest import login

def test_users_list_is_subtree_scoped(client, org):
    login(client, "saket")
    names = {u["name"] for u in client.get("/api/users").json()}
    assert names == {"Saket"}

def test_siddhant_sees_team(client, org):
    login(client, "siddhant")
    names = {u["name"] for u in client.get("/api/users").json()}
    assert names == {"Siddhant", "Shivam", "Saket", "Paras"}

def test_user_detail_forbidden_outside_subtree(client, org):
    login(client, "saket")
    res = client.get(f"/api/users/{org['siddhant'].id}")
    assert res.status_code == 403

def test_projects_listable_by_anyone(client, org, db):
    from app.db.models import Project
    db.add(Project(name="AI Platform Development")); db.commit()
    login(client, "saket")
    assert client.get("/api/projects").status_code == 200
```

- [ ] **Step 2: Run — fail (404 routes)**

- [ ] **Step 3: Implement**

`backend/app/services/audit.py` (full version):
```python
from sqlalchemy.orm import Session
from app.db.models import AuditLog, User


def log_audit(db: Session, *, actor: User | None, action: str, entity: str,
              entity_id: str | None = None, detail: dict | None = None,
              via_ai: bool = False) -> None:
    try:
        db.add(AuditLog(
            actor_id=actor.id if actor else None,
            actor_name=actor.name if actor else ("AI (approved)" if via_ai else "System"),
            via_ai=via_ai, action=action, entity=entity,
            entity_id=entity_id, detail=detail,
        ))
        db.commit()
    except Exception:  # audit must never break the request
        db.rollback()
```

`backend/app/api/users.py`:
```python
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from app.core.deps import get_current_user, get_db
from app.core.rbac import can_manage, can_view, visible_user_ids
from app.db.models import User
from app.schemas import UserOut

router = APIRouter(prefix="/api", tags=["users"])


@router.get("/users")
def list_users(db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    ids = visible_user_ids(db, me)
    users = db.execute(
        select(User).options(joinedload(User.project), joinedload(User.manager))
        .where(User.id.in_(ids)).order_by(User.name)
    ).unique().scalars().all()
    return [
        UserOut.from_user(u).model_dump() | {
            "projectName": u.project.name if u.project else None,
            "managerName": u.manager.name if u.manager else None,
        } for u in users
    ]


@router.get("/users/{user_id}")
def get_user(user_id: uuid.UUID, db: Session = Depends(get_db),
             me: User = Depends(get_current_user)):
    if not can_view(db, me, user_id):
        raise HTTPException(403, "Not allowed")
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "Not found")
    return UserOut.from_user(u).model_dump() | {
        "projectName": u.project.name if u.project else None,
        "managerName": u.manager.name if u.manager else None,
        "canManage": can_manage(db, me, user_id),
    }
```

`backend/app/api/projects.py`:
```python
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.deps import get_current_user, get_db
from app.db.models import Project, User

router = APIRouter(prefix="/api", tags=["projects"])


@router.get("/projects")
def list_projects(db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    rows = db.execute(select(Project).order_by(Project.name)).scalars().all()
    return [{"id": str(p.id), "name": p.name, "description": p.description,
             "status": p.status} for p in rows]
```
Register both routers in `app/main.py`.

- [ ] **Step 4: Run — pass. Commit** `feat(backend): users + projects endpoints, audit service`

---

### Task 11: Standups router

**Files:**
- Create: `backend/app/api/standups.py`; register in `main.py`
- Create: `backend/app/services/dates.py`
- Test: `backend/tests/test_standups.py`

- [ ] **Step 1: Write the failing tests**

```python
from tests.conftest import login

def put(client, **kw):
    body = {"date": "2026-06-12", "kind": "morning", "yesterday": "y",
            "today": "t", "blockers": None} | kw
    return client.put("/api/standups", json=body)

def test_self_upsert_and_update(client, org):
    login(client, "saket")
    assert put(client).status_code == 200
    assert put(client, today="changed").status_code == 200  # conflict-update
    rows = client.get("/api/standups?from=2026-06-12&to=2026-06-12").json()
    assert len(rows) == 1 and rows[0]["today"] == "changed"

def test_manager_can_post_for_report(client, org):
    login(client, "siddhant")
    assert put(client, userId=str(org["saket"].id)).status_code == 200

def test_report_cannot_post_for_manager(client, org):
    login(client, "saket")
    assert put(client, userId=str(org["siddhant"].id)).status_code == 403

def test_list_is_scoped(client, org):
    login(client, "siddhant"); put(client)
    login(client, "saket")
    rows = client.get("/api/standups?from=2026-06-12&to=2026-06-12").json()
    assert all(r["userName"] == "Saket" for r in rows)
```
(Note: `client` keeps cookies between `login` calls — last login wins, which the tests rely on.)

- [ ] **Step 2: Run — fail**

- [ ] **Step 3: Implement**

`backend/app/services/dates.py` (port of `lib/utils.ts` date helpers):
```python
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from app.core.config import get_settings


def today_key() -> date:
    return datetime.now(ZoneInfo(get_settings().APP_TIMEZONE)).date()


def month_key(d: date | None = None) -> date:
    d = d or today_key()
    return d.replace(day=1)


def shift_month(d: date, delta: int) -> date:
    y, m = d.year, d.month - 1 + delta
    return date(y + m // 12, m % 12 + 1, 1)


def shift_date(d: date, delta: int) -> date:
    return d + timedelta(days=delta)
```

`backend/app/api/standups.py`:
```python
import uuid
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, joinedload
from app.core.deps import get_current_user, get_db
from app.core.rbac import can_manage, visible_user_ids
from app.db.models import Standup, User
from app.services.audit import log_audit

router = APIRouter(prefix="/api", tags=["standups"])


class StandupIn(BaseModel):
    userId: uuid.UUID | None = None
    date: date
    kind: str
    yesterday: str | None = None
    today: str | None = None
    blockers: str | None = None
```
`from` is a Python reserved word, so the list endpoint declares query aliases:
```python
from fastapi import Query

@router.get("/standups")
def list_standups(
    date_from: date = Query(alias="from"),
    date_to: date = Query(alias="to"),
    db: Session = Depends(get_db), me: User = Depends(get_current_user),
):
    ids = visible_user_ids(db, me)
    rows = db.execute(
        select(Standup).options(joinedload(Standup.user))
        .where(Standup.user_id.in_(ids), Standup.date >= date_from, Standup.date <= date_to)
        .order_by(Standup.date.desc())
    ).scalars().all()
    return [{
        "id": str(s.id), "userId": str(s.user_id), "userName": s.user.name,
        "date": s.date.isoformat(), "kind": s.kind, "yesterday": s.yesterday,
        "today": s.today, "blockers": s.blockers, "source": s.source,
    } for s in rows]


@router.put("/standups")
def upsert_standup(body: StandupIn, db: Session = Depends(get_db),
                   me: User = Depends(get_current_user)):
    target = body.userId or me.id
    if target != me.id and not can_manage(db, me, target):
        raise HTTPException(403, "Not allowed to edit this member's standup")
    kind = "evening" if body.kind == "evening" else "morning"

    def clean(v): return v.strip() if v and v.strip() else None
    stmt = pg_insert(Standup).values(
        user_id=target, date=body.date, kind=kind,
        yesterday=clean(body.yesterday), today=clean(body.today),
        blockers=clean(body.blockers), source="manual",
    ).on_conflict_do_update(
        constraint="standup_user_date_kind_idx",
        set_={"yesterday": clean(body.yesterday), "today": clean(body.today),
              "blockers": clean(body.blockers)},
    )
    db.execute(stmt)
    db.commit()
    log_audit(db, actor=me, action="standup.upsert", entity="standup",
              entity_id=f"{target}/{body.date}/{kind}")
    return {"ok": True}
```

- [ ] **Step 4: Run — pass. Commit** `feat(backend): standups endpoints`

---

### Task 12: Tasks router

**Files:**
- Create: `backend/app/api/tasks.py`; register in `main.py`
- Test: `backend/tests/test_tasks.py`

- [ ] **Step 1: Write the failing tests**

```python
import uuid
from tests.conftest import login

def mk_task(client, **kw):
    body = {"title": "Test task", "month": "2026-06-01"} | kw
    return client.post("/api/tasks", json=body)

def test_create_update_delete_own_task(client, org):
    login(client, "saket")
    t = mk_task(client).json()
    r = client.patch(f"/api/tasks/{t['id']}", json={"status": "Done"})
    assert r.json()["percentComplete"] == 100  # Done forces 100
    assert client.delete(f"/api/tasks/{t['id']}").status_code == 200

def test_manager_comment_is_manager_only(client, org):
    login(client, "saket")
    t = mk_task(client).json()
    res = client.patch(f"/api/tasks/{t['id']}/comment", json={"managerComments": "x"})
    assert res.status_code == 403
    login(client, "siddhant")
    res = client.patch(f"/api/tasks/{t['id']}/comment", json={"managerComments": "good"})
    assert res.status_code == 200

def test_report_cannot_touch_managers_task(client, org):
    login(client, "siddhant")
    t = mk_task(client).json()
    login(client, "saket")
    assert client.patch(f"/api/tasks/{t['id']}", json={"status": "Done"}).status_code == 403
    assert client.get("/api/tasks?month=2026-06-01").json() == []  # not even visible

def test_create_for_report(client, org):
    login(client, "siddhant")
    assert mk_task(client, userId=str(org["saket"].id)).status_code == 200
```

- [ ] **Step 2: Run — fail**

- [ ] **Step 3: Implement `backend/app/api/tasks.py`** (ports `createTask`/`updateTask`/`updateManagerComment`/`deleteTask` + `assertTaskAccess`)

```python
import uuid
from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from app.core.deps import get_current_user, get_db
from app.core.rbac import can_manage, visible_user_ids
from app.db.models import Task, User
from app.services.audit import log_audit
from app.services.dates import month_key

router = APIRouter(prefix="/api", tags=["tasks"])


class TaskCreate(BaseModel):
    userId: uuid.UUID | None = None
    title: str
    month: date | None = None
    projectId: uuid.UUID | None = None
    startDate: date | None = None
    endDate: date | None = None


class TaskUpdate(BaseModel):
    title: str | None = None
    status: str | None = None
    percentComplete: int | None = None
    weeklyUpdate: str | None = None
    blockers: str | None = None
    startDate: date | None = None
    endDate: date | None = None


def task_out(t: Task) -> dict:
    return {
        "id": str(t.id), "userId": str(t.user_id), "userName": t.user.name,
        "projectId": str(t.project_id) if t.project_id else None,
        "month": t.month.isoformat(), "title": t.title, "status": t.status,
        "startDate": t.start_date.isoformat() if t.start_date else None,
        "endDate": t.end_date.isoformat() if t.end_date else None,
        "percentComplete": t.percent_complete, "weeklyUpdate": t.weekly_update,
        "blockers": t.blockers, "managerComments": t.manager_comments,
    }


def _load_task_checked(db: Session, me: User, task_id: uuid.UUID,
                       manager_only: bool = False) -> Task:
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    manages = can_manage(db, me, task.user_id)
    if manager_only:
        if not manages:
            raise HTTPException(403, "Manager access required")
    elif task.user_id != me.id and not manages:
        raise HTTPException(403, "Not allowed")
    return task


@router.get("/tasks")
def list_tasks(month: date, userId: uuid.UUID | None = None,
               db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    ids = visible_user_ids(db, me)
    q = (select(Task).options(joinedload(Task.user))
         .where(Task.user_id.in_(ids), Task.month == month).order_by(Task.created_at))
    if userId:
        if userId not in set(ids):
            raise HTTPException(403, "Not allowed")
        q = q.where(Task.user_id == userId)
    return [task_out(t) for t in db.execute(q).scalars().all()]


@router.post("/tasks")
def create_task(body: TaskCreate, db: Session = Depends(get_db),
                me: User = Depends(get_current_user)):
    target = body.userId or me.id
    if target != me.id and not can_manage(db, me, target):
        raise HTTPException(403, "Not allowed")
    if not body.title.strip():
        raise HTTPException(400, "Title required")
    t = Task(user_id=target, title=body.title.strip(), month=body.month or month_key(),
             status="Not Started", project_id=body.projectId,
             start_date=body.startDate, end_date=body.endDate)
    db.add(t); db.commit(); db.refresh(t)
    log_audit(db, actor=me, action="task.create", entity="task", entity_id=str(t.id),
              detail={"title": t.title})
    return task_out(t)


@router.patch("/tasks/{task_id}")
def update_task(task_id: uuid.UUID, body: TaskUpdate, db: Session = Depends(get_db),
                me: User = Depends(get_current_user)):
    task = _load_task_checked(db, me, task_id)
    before = {"status": task.status, "pct": task.percent_complete}
    data = body.model_dump(exclude_unset=True)
    if "title" in data and data["title"]:
        task.title = data["title"]
    if "status" in data and data["status"]:
        task.status = data["status"]
    if task.status == "Done":
        task.percent_complete = 100
    elif "percentComplete" in data and data["percentComplete"] is not None:
        task.percent_complete = max(0, min(100, data["percentComplete"]))
    for src, dst in [("weeklyUpdate", "weekly_update"), ("blockers", "blockers"),
                     ("startDate", "start_date"), ("endDate", "end_date")]:
        if src in data:
            setattr(task, dst, data[src])
    task.updated_at = datetime.utcnow()
    db.commit(); db.refresh(task)
    log_audit(db, actor=me, action="task.update", entity="task", entity_id=str(task.id),
              detail={"before": before,
                      "after": {"status": task.status, "pct": task.percent_complete}})
    return task_out(task)


class CommentIn(BaseModel):
    managerComments: str | None = None


@router.patch("/tasks/{task_id}/comment")
def update_comment(task_id: uuid.UUID, body: CommentIn, db: Session = Depends(get_db),
                   me: User = Depends(get_current_user)):
    task = _load_task_checked(db, me, task_id, manager_only=True)
    task.manager_comments = body.managerComments
    task.updated_at = datetime.utcnow()
    db.commit()
    log_audit(db, actor=me, action="task.comment", entity="task", entity_id=str(task.id))
    return {"ok": True}


@router.delete("/tasks/{task_id}")
def delete_task(task_id: uuid.UUID, db: Session = Depends(get_db),
                me: User = Depends(get_current_user)):
    task = _load_task_checked(db, me, task_id)
    title = task.title
    db.delete(task); db.commit()
    log_audit(db, actor=me, action="task.delete", entity="task", entity_id=str(task_id),
              detail={"title": title})
    return {"ok": True}
```

- [ ] **Step 4: Run — pass. Commit** `feat(backend): tasks endpoints`

---

### Task 13: Reviews/tracker router + xlsx export

**Files:**
- Create: `backend/app/api/reviews.py`; register in `main.py`
- Test: `backend/tests/test_reviews.py`

- [ ] **Step 1: Write the failing tests**

```python
from tests.conftest import login

def put_review(client, user_id, **kw):
    body = {"userId": user_id, "month": "2026-06-01", "status": "On Track",
            "allocationPct": 100, "tasksPlanned": 10, "tasksCompleted": 8,
            "perfScore": 4.5, "project": "AI", "coreTasks": "ML", "remarks": None} | kw
    return client.put("/api/reviews", json=body)

def test_manager_upserts_review(client, org):
    login(client, "siddhant")
    assert put_review(client, str(org["saket"].id)).status_code == 200
    assert put_review(client, str(org["saket"].id), tasksCompleted=9).status_code == 200
    rows = client.get("/api/reviews?month=2026-06-01").json()
    saket = next(r for r in rows if r["userName"] == "Saket")
    assert saket["tasksCompleted"] == 9

def test_member_cannot_upsert_own_review(client, org):
    login(client, "saket")
    assert put_review(client, str(org["saket"].id)).status_code == 403

def test_copy_previous_month(client, org):
    login(client, "siddhant")
    put_review(client, str(org["saket"].id), month="2026-05-01")
    res = client.post("/api/reviews/copy", json={"month": "2026-06-01"})
    assert res.status_code == 200
    rows = client.get("/api/reviews?month=2026-06-01").json()
    copied = next(r for r in rows if r["userName"] == "Saket")
    assert copied["tasksPlanned"] == 0 and copied["project"] == "AI"

def test_export_is_xlsx(client, org):
    login(client, "siddhant")
    res = client.get("/api/reviews/export?month=2026-06-01")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml")
```

- [ ] **Step 2: Run — fail**

- [ ] **Step 3: Implement `backend/app/api/reviews.py`** (ports `upsertMonthlyReview`, `copyTrackerFromPreviousMonth`, the export route)

```python
import io
import uuid
from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, joinedload
from openpyxl import Workbook
from app.core.deps import get_current_user, get_db
from app.core.rbac import can_manage, is_manager, visible_user_ids
from app.db.models import MonthlyReview, User
from app.services.audit import log_audit
from app.services.dates import shift_month

router = APIRouter(prefix="/api", tags=["reviews"])


class ReviewIn(BaseModel):
    userId: uuid.UUID
    month: date
    project: str | None = None
    coreTasks: str | None = None
    allocationPct: int = 100
    status: str = "On Track"
    tasksPlanned: int = 0
    tasksCompleted: int = 0
    perfScore: float | None = None
    remarks: str | None = None


def review_out(r: MonthlyReview) -> dict:
    return {
        "id": str(r.id), "userId": str(r.user_id), "userName": r.user.name,
        "userRole": r.user.role_title, "month": r.month.isoformat(),
        "project": r.project, "coreTasks": r.core_tasks,
        "allocationPct": r.allocation_pct, "status": r.status,
        "tasksPlanned": r.tasks_planned, "tasksCompleted": r.tasks_completed,
        "perfScore": float(r.perf_score) if r.perf_score is not None else None,
        "remarks": r.remarks,
    }


@router.get("/reviews")
def list_reviews(month: date, userId: uuid.UUID | None = None,
                 db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    ids = visible_user_ids(db, me)
    q = (select(MonthlyReview).options(joinedload(MonthlyReview.user))
         .where(MonthlyReview.month == month, MonthlyReview.user_id.in_(ids)))
    if userId:
        if userId not in set(ids):
            raise HTTPException(403, "Not allowed")
        q = q.where(MonthlyReview.user_id == userId)
    return [review_out(r) for r in db.execute(q).scalars().all()]


@router.put("/reviews")
def upsert_review(body: ReviewIn, db: Session = Depends(get_db),
                  me: User = Depends(get_current_user)):
    if not can_manage(db, me, body.userId):
        raise HTTPException(403, "Manager access required")
    score = max(1.0, min(5.0, body.perfScore)) if body.perfScore is not None else None
    values = dict(
        user_id=body.userId, month=body.month, project=body.project,
        core_tasks=body.coreTasks,
        allocation_pct=max(0, min(100, body.allocationPct)),
        status=body.status or "On Track",
        tasks_planned=max(0, min(1000, body.tasksPlanned)),
        tasks_completed=max(0, min(1000, body.tasksCompleted)),
        perf_score=score, remarks=body.remarks, updated_at=datetime.utcnow(),
    )
    stmt = pg_insert(MonthlyReview).values(**values).on_conflict_do_update(
        constraint="monthly_user_month_idx",
        set_={k: v for k, v in values.items() if k not in ("user_id", "month")},
    )
    db.execute(stmt); db.commit()
    log_audit(db, actor=me, action="review.upsert", entity="monthly_review",
              entity_id=f"{body.userId}/{body.month}",
              detail={"status": values["status"], "score": score})
    return {"ok": True}


class CopyIn(BaseModel):
    month: date


@router.post("/reviews/copy")
def copy_previous(body: CopyIn, db: Session = Depends(get_db),
                  me: User = Depends(get_current_user)):
    if not is_manager(db, me):
        raise HTTPException(403, "Manager access required")
    prev = shift_month(body.month, -1)
    ids = visible_user_ids(db, me)
    prev_rows = db.execute(select(MonthlyReview).where(
        MonthlyReview.month == prev, MonthlyReview.user_id.in_(ids))).scalars().all()
    have = set(db.execute(select(MonthlyReview.user_id).where(
        MonthlyReview.month == body.month,
        MonthlyReview.user_id.in_(ids))).scalars())
    copied = 0
    for r in prev_rows:
        if r.user_id in have:
            continue
        db.add(MonthlyReview(user_id=r.user_id, month=body.month, project=r.project,
                             core_tasks=r.core_tasks, allocation_pct=r.allocation_pct,
                             status="On Track", tasks_planned=0, tasks_completed=0))
        copied += 1
    db.commit()
    if copied:
        log_audit(db, actor=me, action="review.copy_month", entity="monthly_review",
                  entity_id=str(body.month), detail={"copied": copied, "from": str(prev)})
    return {"copied": copied}


@router.get("/reviews/export")
def export_xlsx(month: date, db: Session = Depends(get_db),
                me: User = Depends(get_current_user)):
    ids = visible_user_ids(db, me)
    members = db.execute(select(User).where(User.id.in_(ids), User.active)
                         .order_by(User.name)).scalars().all()
    reviews = {r.user_id: r for r in db.execute(
        select(MonthlyReview).where(MonthlyReview.month == month,
                                    MonthlyReview.user_id.in_(ids))).scalars()}
    wb = Workbook()
    ws = wb.active
    ws.title = "Monthly Performance Tracker"
    ws.append(["IT Team Monthly Resource Allocation & Performance Tracker"])
    ws.append([f"Reporting Period: {month.strftime('%B %Y')}"])
    ws.append([])
    ws.append(["Resource Name", "Role", "Assigned Project",
               "Core Tasks / Key Responsibilities", "Allocation %", "Current Status",
               "Tasks Planned", "Tasks Completed", "Perf. Score (1-5)",
               "Completion Rate", "Key Blockers / Remarks"])
    planned = completed = 0
    scores: list[float] = []
    for m in members:
        r = reviews.get(m.id)
        rate = (r.tasks_completed / r.tasks_planned) if r and r.tasks_planned else None
        if r:
            planned += r.tasks_planned; completed += r.tasks_completed
            if r.perf_score:
                scores.append(float(r.perf_score))
        ws.append([m.name, m.role_title, r.project if r else "",
                   r.core_tasks if r else "",
                   (r.allocation_pct if r else m.allocation_pct) / 100,
                   r.status if r else "", r.tasks_planned if r else 0,
                   r.tasks_completed if r else 0,
                   float(r.perf_score) if r and r.perf_score else "",
                   rate if rate is not None else "", r.remarks if r else ""])
    ws.append(["Average / Total", "", "", "", "", "", planned, completed,
               round(sum(scores) / len(scores), 2) if scores else "",
               (completed / planned) if planned else "", ""])
    for col, w in zip("ABCDEFGHIJK", [22, 18, 22, 40, 12, 14, 12, 14, 14, 14, 40]):
        ws.column_dimensions[col].width = w
    buf = io.BytesIO()
    wb.save(buf); buf.seek(0)
    fname = f"Pulse_Tracker_{month.strftime('%Y-%m')}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )
```

- [ ] **Step 4: Run — pass. Commit** `feat(backend): monthly tracker endpoints + xlsx export`

---

### Task 14: Dashboard + audit routers

**Files:**
- Create: `backend/app/api/dashboard.py`, `backend/app/api/audit.py`; register in `main.py`
- Test: `backend/tests/test_dashboard.py`

- [ ] **Step 1: Write the failing tests**

```python
from tests.conftest import login

def test_dashboard_shape_and_scoping(client, org):
    login(client, "saket")
    d = client.get("/api/dashboard?month=2026-06-01").json()
    assert set(d) >= {"stats", "reviews", "trend", "blockers", "standupsToday", "recentAudit"}
    assert d["stats"]["activeMembers"] == 1   # saket only sees himself

def test_audit_requires_manager(client, org):
    login(client, "saket")
    assert client.get("/api/audit").status_code == 403
    login(client, "siddhant")
    assert client.get("/api/audit").status_code == 200
```

- [ ] **Step 2: Run — fail**

- [ ] **Step 3: Implement** (port of the dashboard page's queries — `frontend/src/app/(app)/page.tsx:20-66`)

`backend/app/api/dashboard.py`:
```python
from datetime import date
from fastapi import APIRouter, Depends
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload
from app.core.deps import get_current_user, get_db
from app.core.rbac import visible_user_ids
from app.db.models import AuditLog, MonthlyReview, Standup, Task, User
from app.services.dates import shift_month, today_key

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard")
def dashboard(month: date, db: Session = Depends(get_db),
              me: User = Depends(get_current_user)):
    ids = visible_user_ids(db, me)
    members = db.execute(select(User).where(User.id.in_(ids), User.active)
                         .order_by(User.name)).scalars().all()
    today = today_key()
    six_ago = shift_month(month, -5)

    reviews = db.execute(
        select(MonthlyReview).options(joinedload(MonthlyReview.user))
        .where(MonthlyReview.month == month, MonthlyReview.user_id.in_(ids))
    ).scalars().all()
    trend_rows = db.execute(
        select(MonthlyReview).where(MonthlyReview.month >= six_ago,
                                    MonthlyReview.user_id.in_(ids))
    ).scalars().all()
    month_tasks = db.execute(
        select(Task).options(joinedload(Task.user))
        .where(Task.month == month, Task.user_id.in_(ids))
    ).scalars().all()
    todays = db.execute(
        select(Standup).where(Standup.date == today, Standup.user_id.in_(ids))
    ).scalars().all()
    recent = db.execute(select(AuditLog).order_by(desc(AuditLog.created_at)).limit(8)
                        ).scalars().all()

    planned = sum(r.tasks_planned for r in reviews)
    completed = sum(r.tasks_completed for r in reviews)
    scores = [float(r.perf_score) for r in reviews if r.perf_score]

    by_month: dict[str, list[float]] = {}
    for r in trend_rows:
        if r.perf_score:
            by_month.setdefault(r.month.isoformat(), []).append(float(r.perf_score))
    trend = []
    for i in range(5, -1, -1):
        k = shift_month(month, -i)
        arr = by_month.get(k.isoformat())
        trend.append({"month": k.strftime("%b"),
                      "avg": round(sum(arr) / len(arr), 2) if arr else None})

    return {
        "stats": {
            "activeMembers": len(members),
            "avgScore": round(sum(scores) / len(scores), 1) if scores else None,
            "planned": planned, "completed": completed,
            "completionRate": round(completed / planned * 100) if planned else None,
        },
        "reviews": [{
            "userId": str(r.user_id), "userName": r.user.name, "status": r.status,
            "tasksPlanned": r.tasks_planned, "tasksCompleted": r.tasks_completed,
            "remarks": r.remarks,
        } for r in reviews],
        "trend": trend,
        "blockers": [{
            "taskId": str(t.id), "userName": t.user.name, "title": t.title,
            "blockers": t.blockers, "status": t.status,
        } for t in month_tasks if t.blockers or t.status == "Blocked"],
        "standupsToday": {
            "date": today.isoformat(),
            "members": [{
                "id": str(m.id), "name": m.name, "roleTitle": m.role_title,
                "morning": any(s.user_id == m.id and s.kind == "morning" for s in todays),
                "evening": any(s.user_id == m.id and s.kind == "evening" for s in todays),
            } for m in members],
        },
        "recentAudit": [{
            "id": str(a.id), "actorName": a.actor_name, "action": a.action,
            "viaAi": a.via_ai, "createdAt": a.created_at.isoformat(),
        } for a in recent],
    }
```

`backend/app/api/audit.py`:
```python
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session
from app.core.deps import get_current_user, get_db
from app.core.rbac import is_manager
from app.db.models import AuditLog, User

router = APIRouter(prefix="/api", tags=["audit"])


@router.get("/audit")
def list_audit(limit: int = 100, db: Session = Depends(get_db),
               me: User = Depends(get_current_user)):
    if not is_manager(db, me):
        raise HTTPException(403, "Manager access required")
    rows = db.execute(select(AuditLog).order_by(desc(AuditLog.created_at))
                      .limit(min(limit, 500))).scalars().all()
    return [{
        "id": str(a.id), "actorName": a.actor_name, "viaAi": a.via_ai,
        "action": a.action, "entity": a.entity, "entityId": a.entity_id,
        "detail": a.detail, "createdAt": a.created_at.isoformat(),
    } for a in rows]
```

- [ ] **Step 4: Run — pass. Commit** `feat(backend): dashboard aggregate + audit endpoints`

---

### Task 15: Admin router

**Files:**
- Create: `backend/app/api/admin.py`; register in `main.py`
- Test: `backend/tests/test_admin.py`

- [ ] **Step 1: Write the failing tests**

```python
from tests.conftest import login

def as_admin(client, org, db):
    org["siddhant"].is_admin = True
    db.commit()
    return login(client, "siddhant")

def test_non_admin_403(client, org):
    login(client, "siddhant")
    assert client.post("/api/admin/users", json={"name": "X", "email": "x@k.com"}).status_code == 403

def test_create_and_update_user(client, org, db):
    as_admin(client, org, db)
    u = client.post("/api/admin/users",
                    json={"name": "Hari Om", "email": "hari@klypup.com",
                          "password": "longenough1"}).json()
    res = client.patch(f"/api/admin/users/{u['id']}", json={"roleTitle": "Sr. DevOps"})
    assert res.json()["ok"] is True

def test_cycle_rejected(client, org, db):
    as_admin(client, org, db)
    res = client.patch(f"/api/admin/users/{org['satish'].id}",
                       json={"managerId": str(org['saket'].id)})
    assert res.status_code == 400  # satish<-...<-saket would loop

def test_cannot_self_demote(client, org, db):
    as_admin(client, org, db)
    res = client.patch(f"/api/admin/users/{org['siddhant'].id}", json={"isAdmin": False})
    assert res.status_code == 400

def test_duplicate_email_409(client, org, db):
    as_admin(client, org, db)
    res = client.patch(f"/api/admin/users/{org['saket'].id}",
                       json={"email": "shivam@klypup.com"})
    assert res.status_code == 409

def test_projects_crud(client, org, db):
    as_admin(client, org, db)
    p = client.post("/api/admin/projects", json={"name": "New Proj"}).json()
    assert client.delete(f"/api/admin/projects/{p['id']}").status_code == 200
```

- [ ] **Step 2: Run — fail**

- [ ] **Step 3: Implement `backend/app/api/admin.py`** (ports `admin-actions.ts`: partial update, cycle walk, self-demote guard, unique-email handling)

```python
import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.deps import get_db, require_admin
from app.core.security import hash_password
from app.db.models import Project, User
from app.services.audit import log_audit

router = APIRouter(prefix="/api/admin", tags=["admin"])


def would_create_cycle(db: Session, user_id: uuid.UUID,
                       manager_id: uuid.UUID | None) -> bool:
    current, hops = manager_id, 0
    while current and hops < 50:
        if current == user_id:
            return True
        current = db.execute(select(User.manager_id)
                             .where(User.id == current)).scalar_one_or_none()
        hops += 1
    return False


class UserCreate(BaseModel):
    name: str
    email: str
    password: str | None = None
    roleTitle: str | None = None
    managerId: uuid.UUID | None = None
    projectId: uuid.UUID | None = None


class UserPatch(BaseModel):
    name: str | None = None
    email: str | None = None
    roleTitle: str | None = None
    managerId: uuid.UUID | None = None
    projectId: uuid.UUID | None = None
    allocationPct: int | None = None
    isAdmin: bool | None = None
    active: bool | None = None
    newPassword: str | None = None


@router.post("/users")
def create_user(body: UserCreate, db: Session = Depends(get_db),
                me: User = Depends(require_admin)):
    if body.password and len(body.password) < 8:
        raise HTTPException(400, "Password must be at least 8 characters")
    u = User(name=body.name.strip(), email=body.email.lower().strip(),
             password_hash=hash_password(body.password) if body.password else None,
             role_title=body.roleTitle or "Team Member",
             manager_id=body.managerId, project_id=body.projectId)
    db.add(u)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "That email is already in use")
    db.refresh(u)
    log_audit(db, actor=me, action="user.create", entity="user", entity_id=str(u.id),
              detail={"email": u.email})
    return {"id": str(u.id)}


@router.patch("/users/{user_id}")
def update_user(user_id: uuid.UUID, body: UserPatch, db: Session = Depends(get_db),
                me: User = Depends(require_admin)):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "Not found")
    data = body.model_dump(exclude_unset=True)
    if "name" in data:
        if not (data["name"] or "").strip():
            raise HTTPException(400, "Name can't be empty")
        u.name = data["name"].strip()
    if "email" in data:
        if not (data["email"] or "").strip():
            raise HTTPException(400, "Email can't be empty")
        u.email = data["email"].lower().strip()
    if "roleTitle" in data:
        u.role_title = data["roleTitle"] or "Team Member"
    if "managerId" in data:
        if data["managerId"] and would_create_cycle(db, user_id, data["managerId"]):
            raise HTTPException(400, "That manager assignment would create a reporting cycle")
        u.manager_id = data["managerId"]
    if "projectId" in data:
        u.project_id = data["projectId"]
    if "allocationPct" in data:
        pct = data["allocationPct"]
        if pct is None or pct < 0 or pct > 100:
            raise HTTPException(400, "Allocation must be between 0 and 100")
        u.allocation_pct = pct
    if user_id == me.id and (data.get("isAdmin") is False or data.get("active") is False):
        raise HTTPException(400,
            "You can't remove your own admin access or deactivate yourself")
    if "isAdmin" in data:
        u.is_admin = bool(data["isAdmin"])
    if "active" in data:
        u.active = bool(data["active"])
    password_changed = False
    if data.get("newPassword"):
        if len(data["newPassword"]) < 8:
            raise HTTPException(400, "Password must be at least 8 characters")
        u.password_hash = hash_password(data["newPassword"])
        password_changed = True
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "That email is already in use")
    log_audit(db, actor=me,
              action="user.update+password_reset" if password_changed else "user.update",
              entity="user", entity_id=str(user_id))
    return {"ok": True, "passwordChanged": password_changed}


class ProjectCreate(BaseModel):
    name: str
    description: str | None = None


@router.post("/projects")
def create_project(body: ProjectCreate, db: Session = Depends(get_db),
                   me: User = Depends(require_admin)):
    p = Project(name=body.name.strip(), description=body.description)
    db.add(p)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Project already exists")
    db.refresh(p)
    log_audit(db, actor=me, action="project.create", entity="project",
              detail={"name": p.name})
    return {"id": str(p.id)}


@router.delete("/projects/{project_id}")
def delete_project(project_id: uuid.UUID, db: Session = Depends(get_db),
                   me: User = Depends(require_admin)):
    p = db.get(Project, project_id)
    if p:
        db.delete(p); db.commit()
        log_audit(db, actor=me, action="project.delete", entity="project",
                  entity_id=str(project_id))
    return {"ok": True}
```

- [ ] **Step 4: Run — pass. Commit** `feat(backend): admin endpoints`

---

### Task 16: Strands agents (extraction + digest)

**Files:**
- Create: `backend/app/agents/__init__.py`, `backend/app/agents/bedrock.py`, `backend/app/agents/extraction.py`, `backend/app/agents/digest.py`, `backend/app/services/vtt.py`
- Test: `backend/tests/test_vtt.py`, `backend/tests/test_agents_smoke.py`

- [ ] **Step 1: Write the failing VTT test** (pure function, fully unit-testable)

`backend/tests/test_vtt.py`:
```python
from app.services.vtt import vtt_to_text

SAMPLE = """WEBVTT

1
00:00:01.000 --> 00:00:03.000
<v Siddhant Jaiswal>Good morning team.</v>

2
00:00:03.500 --> 00:00:05.000
<v Siddhant Jaiswal>Let's start.</v>

3
00:00:05.500 --> 00:00:08.000
<v Saket Thakur>Finished the eval suite yesterday.</v>
"""

def test_vtt_merges_consecutive_speakers():
    out = vtt_to_text(SAMPLE)
    assert out.splitlines() == [
        "Siddhant Jaiswal: Good morning team. Let's start.",
        "Saket Thakur: Finished the eval suite yesterday.",
    ]
```

- [ ] **Step 2: Run — fail. Implement `backend/app/services/vtt.py`** (port of `graph.ts:vttToText`)

```python
import re


def vtt_to_text(vtt: str) -> str:
    out: list[str] = []
    last_speaker = ""
    for line in vtt.splitlines():
        if not line.strip():
            continue
        if re.match(r"^WEBVTT", line, re.I) or "-->" in line:
            continue
        if re.match(r"^\d+$", line.strip()) or re.match(r"^(NOTE|STYLE|REGION)\b", line):
            continue
        m = re.match(r"<v\s+([^>]+)>(.*?)(</v>)?$", line, re.I)
        if m:
            speaker = m.group(1).strip()
            text = re.sub(r"<[^>]+>", "", m.group(2)).strip()
            if not text:
                continue
            if speaker == last_speaker and out:
                out[-1] += " " + text
            else:
                out.append(f"{speaker}: {text}")
                last_speaker = speaker
        else:
            text = re.sub(r"<[^>]+>", "", line).strip()
            if text:
                out.append(text)
            last_speaker = ""
    return "\n".join(out)
```

- [ ] **Step 3: Implement the agents** (no unit test for prompt content; smoke test below)

`backend/app/agents/bedrock.py`:
```python
import boto3
from strands.models import BedrockModel
from app.core.config import get_settings


def bedrock_model() -> BedrockModel:
    """Default boto3 credential chain: env keys, shared config, SSO/CLI login.
    The Bedrock bearer-token path is intentionally NOT supported (per spec)."""
    s = get_settings()
    session = boto3.Session(region_name=s.AWS_REGION)
    return BedrockModel(session=session, model_id=s.BEDROCK_MODEL_ID)
```

`backend/app/agents/extraction.py` (Pydantic mirror of the zod schema in `frontend/src/lib/ai.ts`; same system prompt):
```python
from typing import Literal
from pydantic import BaseModel, Field
from strands import Agent
from app.agents.bedrock import bedrock_model


class StandupEntry(BaseModel):
    memberName: str = Field(description="Speaker's name exactly as best identified")
    yesterday: str = Field(default="", description="What they completed / did")
    today: str = Field(default="", description="What they plan to do next")
    blockers: str = Field(default="", description="Blockers or dependencies mentioned")


class TaskUpdateOut(BaseModel):
    memberName: str
    taskTitle: str = Field(description="Existing task this update refers to")
    newStatus: Literal["Not Started", "In Progress", "Blocked", "Done"] | None = None
    percentComplete: int | None = Field(default=None, ge=0, le=100)
    update: str = Field(description="One-line progress note for the task")
    blockers: str | None = None


class NewTaskOut(BaseModel):
    memberName: str
    taskTitle: str
    note: str | None = None


class StandupExtraction(BaseModel):
    summary: str = Field(description="2-3 sentence neutral summary of the meeting")
    entries: list[StandupEntry]
    taskUpdates: list[TaskUpdateOut]
    newTasks: list[NewTaskOut]


def extract_from_transcript(raw: str, kind: str, member_names: list[str],
                            existing_tasks: list[dict]) -> StandupExtraction:
    tasks_txt = "\n".join(f"  - {t['member']}: {t['title']}" for t in existing_tasks) or "  (none)"
    system = f"""You extract structured standup data from meeting transcripts for an IT team.
Rules:
- Map speakers to these team members (fuzzy-match nicknames/diarization labels): {", ".join(member_names)}.
- If a speaker can't be confidently mapped to a listed member, still include them with your best-guess name.
- This is a {kind} standup. For "morning": yesterday = work done since last standup, today = plan for today. For "evening": yesterday = what got done today, today = plan for tomorrow.
- Existing tasks per member (use EXACT titles when an update refers to one):
{tasks_txt}
- Be conservative with status changes and percentages. Never invent work that wasn't said.
- Keep every field concise (max ~2 sentences)."""
    agent = Agent(model=bedrock_model(), system_prompt=system)
    return agent.structured_output(StandupExtraction, f"Transcript:\n\n{raw[:60000]}")
```

`backend/app/agents/digest.py`:
```python
from strands import Agent
from app.agents.bedrock import bedrock_model

SYSTEM = ("You write crisp weekly team digests for an engineering manager. "
          "Plain text with short sections: Highlights, Risks & Blockers, "
          "People watch-outs, Suggested actions. No fluff, no markdown headers "
          "bigger than a line. Max ~250 words.")


def generate_digest(context: str) -> str:
    agent = Agent(model=bedrock_model(), system_prompt=SYSTEM)
    return str(agent(context))
```

- [ ] **Step 4: Add the gated smoke test**

`backend/tests/test_agents_smoke.py`:
```python
import os
import pytest

needs_aws = pytest.mark.skipif(
    not (os.environ.get("AWS_ACCESS_KEY_ID") or os.environ.get("AWS_PROFILE")),
    reason="no AWS credentials in env",
)

@needs_aws
@pytest.mark.bedrock
def test_extraction_smoke():
    from app.agents.extraction import extract_from_transcript
    out = extract_from_transcript(
        "Saket Thakur: Yesterday I finished the eval suite. Today I start fine-tuning. "
        "No blockers.", "morning", ["Saket Thakur"], [])
    assert out.entries and out.entries[0].memberName.lower().startswith("saket")
```
Run: `.venv/bin/pytest -v -m "not bedrock"` → all green.
Optionally (with `aws configure` done): `.venv/bin/pytest -v -m bedrock` → live extraction PASSES.

- [ ] **Step 5: Commit** `feat(backend): Strands extraction + digest agents (boto3 IAM)`

---

### Task 17: Assistant router (transcript pipeline + proposals + digest)

**Files:**
- Create: `backend/app/api/assistant.py`; register in `main.py`
- Test: `backend/tests/test_assistant.py`

- [ ] **Step 1: Write the failing tests** (extraction is monkeypatched — no AWS needed)

```python
import pytest
from tests.conftest import login
from app.agents.extraction import StandupExtraction, StandupEntry, TaskUpdateOut, NewTaskOut

FAKE = StandupExtraction(
    summary="Team is on track.",
    entries=[StandupEntry(memberName="Saket", yesterday="eval suite", today="fine-tuning",
                          blockers="")],
    taskUpdates=[],
    newTasks=[NewTaskOut(memberName="Saket", taskTitle="Fine-tuning scripts")],
)

@pytest.fixture
def fake_ai(monkeypatch):
    monkeypatch.setattr("app.api.assistant.extract_from_transcript",
                        lambda *a, **k: FAKE)
    monkeypatch.setattr("app.api.assistant.generate_digest", lambda ctx: "DIGEST TEXT")

def post_transcript(client):
    # The endpoint mixes Form + File params, so the request must be multipart.
    # A dummy file forces multipart encoding; rawText being non-empty means the
    # endpoint ignores the file entirely (source stays "paste").
    return client.post("/api/assistant/transcripts", data={
        "rawText": "Saket: did eval suite, starting fine-tuning",
        "kind": "morning", "meetingDate": "2026-06-12", "subject": "Standup"},
        files={"file": ("empty.txt", b"")})

def test_member_cannot_process_transcripts(client, org, fake_ai):
    login(client, "saket")
    assert post_transcript(client).status_code == 403

def test_process_creates_proposals(client, org, fake_ai):
    login(client, "siddhant")
    res = post_transcript(client)
    assert res.status_code == 200
    body = res.json()
    assert body["proposalCount"] == 2  # 1 standup + 1 new task
    pend = client.get("/api/assistant/proposals?status=pending").json()
    kinds = sorted(p["kind"] for p in pend)
    assert kinds == ["new_task", "standup"]
    assert all(p["userName"] == "Saket" for p in pend)  # fuzzy-matched

def test_approve_standup_proposal_writes_standup(client, org, fake_ai):
    login(client, "siddhant")
    post_transcript(client)
    pend = client.get("/api/assistant/proposals?status=pending").json()
    standup = next(p for p in pend if p["kind"] == "standup")
    res = client.post(f"/api/assistant/proposals/{standup['id']}/approve")
    assert res.status_code == 200
    rows = client.get("/api/standups?from=2026-06-12&to=2026-06-12").json()
    assert rows and rows[0]["source"] == "ai"

def test_reject_proposal(client, org, fake_ai):
    login(client, "siddhant")
    post_transcript(client)
    pend = client.get("/api/assistant/proposals?status=pending").json()
    res = client.post(f"/api/assistant/proposals/{pend[0]['id']}/reject")
    assert res.status_code == 200

def test_approve_all(client, org, fake_ai):
    login(client, "siddhant")
    tid = post_transcript(client).json()["transcriptId"]
    res = client.post(f"/api/assistant/transcripts/{tid}/approve-all")
    assert res.status_code == 200
    assert client.get("/api/assistant/proposals?status=pending").json() == []

def test_digest(client, org, fake_ai):
    login(client, "siddhant")
    res = client.post("/api/assistant/digest")
    assert res.json()["text"] == "DIGEST TEXT"

def test_teams_listing_disabled_message(client, org):
    login(client, "siddhant")
    body = client.get("/api/assistant/teams?days=3").json()
    assert body["items"] == [] and "Microsoft" in body["error"]
```

- [ ] **Step 2: Run — fail**

- [ ] **Step 3: Implement `backend/app/api/assistant.py`** (port of `ai-actions.ts`: `matchUser`, `processTranscriptCore`, approve/reject/reassign/approve-all, digest)

```python
import uuid
from datetime import datetime
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import desc, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, joinedload
from app.agents.digest import generate_digest
from app.agents.extraction import extract_from_transcript
from app.core.deps import get_current_user, get_db
from app.core.rbac import can_manage, is_manager, visible_user_ids
from app.db.models import (AiProposal, MonthlyReview, Standup, Task, Transcript, User)
from app.services.audit import log_audit
from app.services.dates import month_key, shift_date, today_key
from app.services.vtt import vtt_to_text
import re
from datetime import date as date_t

router = APIRouter(prefix="/api/assistant", tags=["assistant"])

TEAMS_DISABLED_MSG = (
    "Auto-fetch from Teams needs a connected Microsoft account, which arrives with the "
    "Integrations panel (Phase 2). Use the Paste / upload tab — same AI parsing.")


def match_user(name: str, members: list[User]) -> uuid.UUID | None:
    n = name.strip().lower()
    if not n:
        return None
    for m in members:
        if m.name.lower() == n:
            return m.id
    for m in members:
        ml = m.name.lower()
        if ml in n or n in ml:
            return m.id
    first = n.split()[0]
    for m in members:
        if m.name.lower().split()[0] == first:
            return m.id
    return None


def _require_manager(db: Session, me: User):
    if not is_manager(db, me):
        raise HTTPException(403, "Manager access required")


@router.get("/teams")
def teams_listing(days: int = 3, db: Session = Depends(get_db),
                  me: User = Depends(get_current_user)):
    _require_manager(db, me)
    return {"items": [], "error": TEAMS_DISABLED_MSG}


@router.post("/transcripts")
async def process_transcript(
    rawText: str = Form(default=""), kind: str = Form(default="morning"),
    meetingDate: str = Form(default=""), subject: str = Form(default="Standup"),
    file: UploadFile | None = File(default=None),
    db: Session = Depends(get_db), me: User = Depends(get_current_user),
):
    _require_manager(db, me)
    raw = rawText.strip()
    source = "paste"
    if not raw and file is not None:
        raw = (await file.read()).decode("utf-8", errors="replace").strip()
        source = "upload"
    if not raw:
        raise HTTPException(400, "Paste a transcript or attach a .vtt/.txt file.")
    if re.search(r"^WEBVTT", raw, re.I | re.M) or "-->" in raw:
        raw = vtt_to_text(raw)
    kind = kind if kind in ("morning", "evening", "other") else "morning"
    mdate = date_t.fromisoformat(meetingDate) if meetingDate else today_key()
    month = month_key(mdate)

    members = db.execute(
        select(User).where(User.id.in_(visible_user_ids(db, me)), User.active)
    ).scalars().all()
    member_tasks = db.execute(
        select(Task).options(joinedload(Task.user))
        .where(Task.user_id.in_([m.id for m in members]), Task.month == month)
    ).scalars().all()

    t = Transcript(uploader_id=me.id, meeting_subject=subject, meeting_date=mdate,
                   kind=kind, source=source, raw_text=raw)
    db.add(t); db.commit(); db.refresh(t)

    try:
        extraction = extract_from_transcript(
            raw, kind, [m.name for m in members],
            [{"member": mt.user.name, "title": mt.title} for mt in member_tasks])
    except Exception as e:
        db.delete(t); db.commit()
        raise HTTPException(502, "AI extraction failed — check AWS credentials / "
                                 f"model access. Details: {str(e)[:300]}")

    proposals: list[AiProposal] = []
    for entry in extraction.entries:
        if not (entry.yesterday or entry.today or entry.blockers):
            continue
        proposals.append(AiProposal(
            transcript_id=t.id, user_id=match_user(entry.memberName, members),
            kind="standup",
            payload={"memberName": entry.memberName, "yesterday": entry.yesterday,
                     "today": entry.today, "blockers": entry.blockers}))
    for tu in extraction.taskUpdates:
        uid = match_user(tu.memberName, members)
        candidates = [x for x in member_tasks if not uid or x.user_id == uid]
        title = tu.taskTitle.lower()
        matched = next((x for x in candidates if x.title.lower() == title), None) or \
            next((x for x in candidates
                  if title in x.title.lower() or x.title.lower() in title), None)
        proposals.append(AiProposal(
            transcript_id=t.id, user_id=uid, kind="task_update",
            payload={"memberName": tu.memberName, "taskTitle": tu.taskTitle,
                     "matchedTaskId": str(matched.id) if matched else None,
                     "newStatus": tu.newStatus, "percentComplete": tu.percentComplete,
                     "update": tu.update, "blockers": tu.blockers}))
    for nt in extraction.newTasks:
        proposals.append(AiProposal(
            transcript_id=t.id, user_id=match_user(nt.memberName, members),
            kind="new_task",
            payload={"memberName": nt.memberName, "taskTitle": nt.taskTitle,
                     "note": nt.note}))
    db.add_all(proposals)
    t.summary = extraction.summary
    t.processed_at = datetime.utcnow()
    db.commit()
    log_audit(db, actor=me, action="transcript.process", entity="transcript",
              entity_id=str(t.id),
              detail={"subject": subject, "source": source, "proposals": len(proposals)})
    return {"ok": True, "transcriptId": str(t.id), "proposalCount": len(proposals)}


@router.get("/transcripts")
def recent_transcripts(limit: int = 10, db: Session = Depends(get_db),
                       me: User = Depends(get_current_user)):
    _require_manager(db, me)
    rows = db.execute(select(Transcript).order_by(desc(Transcript.created_at))
                      .limit(min(limit, 50))).scalars().all()
    counts = dict(db.execute(
        select(AiProposal.transcript_id, func.count())
        .where(AiProposal.transcript_id.in_([r.id for r in rows]))
        .group_by(AiProposal.transcript_id)).all()) if rows else {}
    return [{
        "id": str(r.id), "subject": r.meeting_subject, "date": r.meeting_date.isoformat(),
        "kind": r.kind, "source": r.source, "summary": r.summary,
        "proposalCount": counts.get(r.id, 0),
    } for r in rows]


@router.get("/proposals")
def list_proposals(status: str = "pending", transcriptId: uuid.UUID | None = None,
                   db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    _require_manager(db, me)
    q = (select(AiProposal)
         .options(joinedload(AiProposal.user), joinedload(AiProposal.transcript))
         .where(AiProposal.status == status).order_by(AiProposal.created_at))
    if transcriptId:
        q = q.where(AiProposal.transcript_id == transcriptId)
    rows = db.execute(q).unique().scalars().all()
    ids = set(visible_user_ids(db, me))
    out = []
    for p in rows:
        in_scope = me.is_admin or (p.user_id in ids) or \
                   (p.user_id is None and p.transcript.uploader_id == me.id)
        if not in_scope:
            continue
        out.append({
            "id": str(p.id), "transcriptId": str(p.transcript_id),
            "userId": str(p.user_id) if p.user_id else None,
            "userName": p.user.name if p.user else None,
            "kind": p.kind, "payload": p.payload, "status": p.status,
            "meetingDate": p.transcript.meeting_date.isoformat(),
            "meetingKind": p.transcript.kind,
            "subject": p.transcript.meeting_subject,
        })
    return out


def _apply_approval(db: Session, me: User, p: AiProposal):
    t = p.transcript
    payload = p.payload
    standup_kind = "evening" if t.kind == "evening" else "morning"
    month = month_key(t.meeting_date)
    if p.kind == "standup":
        stmt = pg_insert(Standup).values(
            user_id=p.user_id, date=t.meeting_date, kind=standup_kind,
            yesterday=payload.get("yesterday") or None,
            today=payload.get("today") or None,
            blockers=payload.get("blockers") or None,
            source="ai", transcript_id=t.id,
        ).on_conflict_do_update(
            constraint="standup_user_date_kind_idx",
            set_={"yesterday": payload.get("yesterday") or None,
                  "today": payload.get("today") or None,
                  "blockers": payload.get("blockers") or None,
                  "source": "ai", "transcript_id": t.id})
        db.execute(stmt)
    elif p.kind == "task_update" and payload.get("matchedTaskId"):
        task = db.get(Task, uuid.UUID(payload["matchedTaskId"]))
        if task:
            stamp = t.meeting_date.strftime("%m-%d")
            if payload.get("update"):
                task.weekly_update = "\n".join(
                    x for x in [task.weekly_update, f"[{stamp}] {payload['update']}"] if x)
            if payload.get("newStatus"):
                task.status = payload["newStatus"]
            if task.status == "Done":
                task.percent_complete = 100
            elif payload.get("percentComplete") is not None:
                task.percent_complete = payload["percentComplete"]
            if payload.get("blockers"):
                task.blockers = payload["blockers"]
            task.updated_at = datetime.utcnow()
    else:  # new_task, or unmatched task_update
        db.add(Task(
            user_id=p.user_id, month=month,
            title=payload.get("taskTitle") or "New task from standup",
            status=payload.get("newStatus") or "In Progress",
            percent_complete=payload.get("percentComplete") or 0,
            weekly_update=payload.get("update") or payload.get("note"),
            blockers=payload.get("blockers") or None,
            start_date=t.meeting_date))
    p.status = "approved"
    p.reviewed_by_id = me.id
    p.reviewed_at = datetime.utcnow()


def _load_pending(db: Session, proposal_id: uuid.UUID) -> AiProposal:
    p = db.execute(select(AiProposal)
                   .options(joinedload(AiProposal.transcript))
                   .where(AiProposal.id == proposal_id)).unique().scalar_one_or_none()
    if not p:
        raise HTTPException(404, "Proposal not found")
    return p


@router.post("/proposals/{proposal_id}/approve")
def approve(proposal_id: uuid.UUID, db: Session = Depends(get_db),
            me: User = Depends(get_current_user)):
    p = _load_pending(db, proposal_id)
    if p.status != "pending":
        return {"ok": True}
    if not p.user_id:
        raise HTTPException(400, "Assign this proposal to a member first")
    if not (p.user_id == me.id or can_manage(db, me, p.user_id) or me.is_admin):
        raise HTTPException(403, "Not allowed")
    _apply_approval(db, me, p)
    db.commit()
    log_audit(db, actor=me, via_ai=True, action=f"proposal.approve.{p.kind}",
              entity="ai_proposal", entity_id=str(p.id), detail=p.payload)
    return {"ok": True}


@router.post("/proposals/{proposal_id}/reject")
def reject(proposal_id: uuid.UUID, db: Session = Depends(get_db),
           me: User = Depends(get_current_user)):
    p = _load_pending(db, proposal_id)
    if p.status != "pending":
        return {"ok": True}
    p.status = "rejected"; p.reviewed_by_id = me.id; p.reviewed_at = datetime.utcnow()
    db.commit()
    log_audit(db, actor=me, action="proposal.reject", entity="ai_proposal",
              entity_id=str(p.id))
    return {"ok": True}


class ReassignIn(BaseModel):
    userId: uuid.UUID


@router.post("/proposals/{proposal_id}/reassign")
def reassign(proposal_id: uuid.UUID, body: ReassignIn, db: Session = Depends(get_db),
             me: User = Depends(get_current_user)):
    p = _load_pending(db, proposal_id)
    if not (can_manage(db, me, body.userId) or body.userId == me.id):
        raise HTTPException(403, "Not allowed")
    p.user_id = body.userId
    db.commit()
    return {"ok": True}


@router.post("/transcripts/{transcript_id}/approve-all")
def approve_all(transcript_id: uuid.UUID, db: Session = Depends(get_db),
                me: User = Depends(get_current_user)):
    pend = db.execute(
        select(AiProposal).options(joinedload(AiProposal.transcript))
        .where(AiProposal.transcript_id == transcript_id,
               AiProposal.status == "pending")).unique().scalars().all()
    approved = 0
    for p in pend:
        if not p.user_id:
            continue
        if not (p.user_id == me.id or can_manage(db, me, p.user_id) or me.is_admin):
            continue
        _apply_approval(db, me, p)
        log_audit(db, actor=me, via_ai=True, action=f"proposal.approve.{p.kind}",
                  entity="ai_proposal", entity_id=str(p.id), detail=p.payload)
        approved += 1
    db.commit()
    return {"approved": approved}


@router.post("/digest")
def digest(db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    _require_manager(db, me)
    ids = visible_user_ids(db, me)
    since = shift_date(today_key(), -7)
    members = db.execute(select(User).where(User.id.in_(ids), User.active)).scalars().all()
    standups = db.execute(
        select(Standup).options(joinedload(Standup.user))
        .where(Standup.user_id.in_(ids), Standup.date >= since)
        .order_by(desc(Standup.date)).limit(60)).scalars().all()
    reviews = db.execute(
        select(MonthlyReview).options(joinedload(MonthlyReview.user))
        .where(MonthlyReview.user_id.in_(ids),
               MonthlyReview.month == month_key())).scalars().all()
    context = "\n".join([
        f"Team ({len(members)}): " + ", ".join(f"{m.name} ({m.role_title})" for m in members),
        "", "This month's tracker:",
        *[f"- {r.user.name}: {r.status}, {r.tasks_completed}/{r.tasks_planned} tasks, "
          f"score {r.perf_score or 'n/a'}. {r.remarks or ''}" for r in reviews],
        "", "Standups (last 7 days):",
        *[f"- {s.date} {s.kind} {s.user.name}: did: {s.yesterday or '-'} | "
          f"next: {s.today or '-'} | blockers: {s.blockers or 'none'}" for s in standups],
    ])
    try:
        text = generate_digest(context)
    except Exception as e:
        raise HTTPException(502, f"Digest generation failed — check Bedrock credentials. {str(e)[:200]}")
    log_audit(db, actor=me, action="digest.generate", entity="digest")
    return {"text": text}
```

- [ ] **Step 4: Run — pass. Commit** `feat(backend): assistant pipeline (transcripts, proposals, digest)`

---

### Task 18: The Saket privacy suite (hard release gate)

**Files:**
- Test: `backend/tests/test_privacy_saket.py`

- [ ] **Step 1: Write the suite** (every ❌ from the spec's privacy matrix that exists in Phase 1; it FAILS only if any earlier task got scoping wrong — expected to pass)

```python
"""THE SAKET SUITE — spec §3 privacy matrix, Phase 1 rows.
A report must never read or write upward or sideways. Every assertion here is
a release gate; extend this file in every later phase (private notes, briefs,
rollups, RAG)."""
import pytest
from tests.conftest import login


@pytest.fixture
def seeded(client, org, db):
    """Siddhant creates data about/around his team + himself."""
    from app.db.models import MonthlyReview, Standup, Task
    from datetime import date
    db.add_all([
        Standup(user_id=org["siddhant"].id, date=date(2026, 6, 12), kind="morning",
                yesterday="mgr work", today="mgr plan"),
        Standup(user_id=org["shivam"].id, date=date(2026, 6, 12), kind="morning",
                yesterday="shivam work", today="shivam plan"),
        Task(user_id=org["siddhant"].id, month=date(2026, 6, 1), title="Mgr task"),
        Task(user_id=org["shivam"].id, month=date(2026, 6, 1), title="Shivam task"),
        MonthlyReview(user_id=org["shivam"].id, month=date(2026, 6, 1),
                      remarks="manager-only remark about shivam"),
    ])
    db.commit()
    return org


def test_saket_user_list_contains_only_saket(client, seeded):
    login(client, "saket")
    assert {u["name"] for u in client.get("/api/users").json()} == {"Saket"}


def test_saket_cannot_read_manager_profile(client, seeded):
    login(client, "saket")
    assert client.get(f"/api/users/{seeded['siddhant'].id}").status_code == 403


def test_saket_sees_no_foreign_standups(client, seeded):
    login(client, "saket")
    rows = client.get("/api/standups?from=2026-06-01&to=2026-06-30").json()
    assert rows == []


def test_saket_sees_no_foreign_tasks_or_reviews(client, seeded):
    login(client, "saket")
    assert client.get("/api/tasks?month=2026-06-01").json() == []
    assert client.get("/api/reviews?month=2026-06-01").json() == []


def test_saket_cannot_filter_into_managers_data(client, seeded):
    login(client, "saket")
    sid = str(seeded["siddhant"].id)
    assert client.get(f"/api/tasks?month=2026-06-01&userId={sid}").status_code == 403
    assert client.get(f"/api/reviews?month=2026-06-01&userId={sid}").status_code == 403


def test_saket_cannot_write_upward_or_sideways(client, seeded):
    login(client, "saket")
    for target in ("siddhant", "shivam"):
        res = client.put("/api/standups", json={
            "userId": str(seeded[target].id), "date": "2026-06-12",
            "kind": "evening", "yesterday": "forged"})
        assert res.status_code == 403, target


def test_saket_blocked_from_manager_surfaces(client, seeded):
    login(client, "saket")
    assert client.get("/api/audit").status_code == 403
    assert client.get("/api/assistant/proposals").status_code == 403
    assert client.get("/api/assistant/transcripts").status_code == 403
    assert client.post("/api/assistant/digest").status_code == 403


def test_saket_dashboard_holds_only_his_own_world(client, seeded):
    login(client, "saket")
    d = client.get("/api/dashboard?month=2026-06-01").json()
    assert d["stats"]["activeMembers"] == 1
    assert d["reviews"] == []
    assert all(m["name"] == "Saket" for m in d["standupsToday"]["members"])


def test_saket_export_excludes_team(client, seeded):
    login(client, "saket")
    res = client.get("/api/reviews/export?month=2026-06-01")
    assert res.status_code == 200  # own export allowed…
    from openpyxl import load_workbook
    import io
    wb = load_workbook(io.BytesIO(res.content))
    text = "\n".join(str(c.value) for row in wb.active.iter_rows() for c in row)
    assert "Shivam" not in text and "manager-only remark" not in text
```

- [ ] **Step 2: Run the full suite**

Run: `.venv/bin/pytest -v -m "not bedrock"`
Expected: ALL PASS. Any failure here is a scoping bug in Tasks 8–17 — fix the router, not the test.

- [ ] **Step 3: Commit** `test(backend): Saket privacy suite (release gate)`

---

### Task 19: Seed port

**Files:**
- Create: `backend/app/db/seed.py`

- [ ] **Step 1: Port `frontend/scripts/seed.ts` 1:1** — same 6 projects, same 7 members (Siddhant admin, others report to him), same June-2026 reviews/tasks, password only for the admin from `SEED_ADMIN_PASSWORD` (default `ChangeMe123!`), same "skip if users exist" guard. Structure:

```python
"""Seed Neon with the June 2026 Excel data. Run: python -m app.db.seed"""
import os
from datetime import date
from sqlalchemy import select
from app.core.security import hash_password
from app.db.base import SessionLocal
from app.db.models import MonthlyReview, Project, Task, User

MONTH = date(2026, 6, 1)

# PROJECTS and MEMBERS: transcribe the literal data from
# frontend/scripts/seed.ts:22-167 — same 6 projects (name/description) and the
# same 7 members with every field (name, email, roleTitle, project, coreTasks,
# status, planned, completed, score, remarks, isAdmin, manager, tasks[]).
PROJECTS: list[dict] = [
    {"name": "Infrastructure / Cloud", "description": "Cloud architecture, CI/CD, environments"},
    # ... remaining 5 rows copied verbatim from seed.ts
]
MEMBERS: list[dict] = [
    # 7 dicts copied verbatim from seed.ts MEMBERS (keys as in the TS object)
]


def main() -> None:
    db = SessionLocal()
    if db.execute(select(User.id).limit(1)).first():
        print("Users already exist — skipping. Truncate tables to re-seed.")
        return

    print("Seeding projects…")
    projects = {}
    for p in PROJECTS:
        row = Project(name=p["name"], description=p["description"])
        db.add(row)
        projects[p["name"]] = row
    db.flush()

    print("Seeding users…")
    admin_hash = hash_password(os.environ.get("SEED_ADMIN_PASSWORD", "ChangeMe123!"))
    users = {}
    for m in MEMBERS:
        u = User(
            name=m["name"], email=m["email"].lower(),
            password_hash=admin_hash if m.get("isAdmin") else None,
            role_title=m["roleTitle"], is_admin=bool(m.get("isAdmin")),
            project_id=projects[m["project"]].id, allocation_pct=100,
        )
        db.add(u)
        users[m["name"]] = u
    db.flush()

    print("Linking managers…")
    for m in MEMBERS:
        if m.get("manager"):
            users[m["name"]].manager_id = users[m["manager"]].id

    print("Seeding June 2026 monthly reviews…")
    for m in MEMBERS:
        db.add(MonthlyReview(
            user_id=users[m["name"]].id, month=MONTH, project=m["project"],
            core_tasks=m["coreTasks"], allocation_pct=100, status=m["status"],
            tasks_planned=m["planned"], tasks_completed=m["completed"],
            perf_score=m["score"], remarks=m["remarks"]))

    print("Seeding tasks…")
    for m in MEMBERS:
        for t in m["tasks"]:
            db.add(Task(
                user_id=users[m["name"]].id, project_id=projects[m["project"]].id,
                month=MONTH, title=t["title"], status=t["status"],
                percent_complete=t["pct"], weekly_update=t.get("update"),
                blockers=t.get("blockers"), start_date=MONTH))

    db.commit()
    print("Done. Sign in as siddhant.jaiswal@klypup.com")


if __name__ == "__main__":
    main()
```
The only thing transcribed by hand is the two data lists — everything else above is complete. Keep the same insert order (projects → users → manager links → reviews → tasks).

- [ ] **Step 2: Verify against the test DB**

```bash
DATABASE_URL=postgresql://postgres:test@localhost:5433/postgres AUTH_SECRET=x \
  .venv/bin/python -m app.db.seed
```
Expected: prints seeding progress then "Done." Re-run prints the skip message. (Test DB only — do NOT run against Neon, which already holds this data.)

- [ ] **Step 3: Commit** `feat(backend): seed script port`

---

### Task 20: Frontend — API client, login, middleware (remove NextAuth)

**Files:**
- Create: `frontend/src/lib/api.ts`, `frontend/src/app/login/login-form.tsx`
- Modify: `frontend/next.config.ts`, `frontend/src/middleware.ts`, `frontend/src/app/login/page.tsx`, `frontend/src/app/(app)/layout.tsx`
- Delete (in Task 23, after everything is rewired): `src/auth.ts`, `src/auth.config.ts`

- [ ] **Step 1: Proxy + API client**

`frontend/next.config.ts` — add rewrites:
```ts
const nextConfig = {
  async rewrites() {
    return [{
      source: "/api/:path*",
      destination: `${process.env.BACKEND_URL ?? "http://localhost:8000"}/api/:path*`,
    }];
  },
};
export default nextConfig;
```
(merge with whatever options already exist in the file).

`frontend/src/lib/api.ts`:
```ts
import { cookies } from "next/headers";
import { redirect } from "next/navigation";

const BASE = process.env.BACKEND_URL ?? "http://localhost:8000";

export async function api<T = unknown>(path: string, init?: RequestInit): Promise<T> {
  const cookie = (await cookies()).toString();
  const res = await fetch(`${BASE}${path}`, {
    cache: "no-store",
    ...init,
    headers: {
      cookie,
      ...(init?.body && !(init.body instanceof FormData)
        ? { "content-type": "application/json" } : {}),
      ...(init?.headers ?? {}),
    },
  });
  if (res.status === 401) redirect("/login");
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try { msg = (await res.json()).detail ?? msg; } catch {}
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export type Me = {
  user: {
    id: string; name: string; email: string; image: string | null;
    roleTitle: string; managerId: string | null; isAdmin: boolean;
    active: boolean; allocationPct: number; projectId: string | null;
  };
  isManager: boolean;
  pendingProposals: number;
};

export const getMe = () => api<Me>("/api/me");
```

- [ ] **Step 2: Middleware (cookie presence check, no NextAuth)**

Replace `frontend/src/middleware.ts` entirely:
```ts
import { NextRequest, NextResponse } from "next/server";

export function middleware(req: NextRequest) {
  const { pathname } = req.nextUrl;
  if (pathname.startsWith("/login")) return NextResponse.next();
  if (!req.cookies.get("pulse_session")) {
    return NextResponse.redirect(new URL("/login", req.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico|.*\\.png$).*)"],
};
```
(Backend still verifies the JWT on every request — middleware is UX only.)

- [ ] **Step 3: Login page → client form**

`frontend/src/app/login/login-form.tsx`:
```tsx
"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { KeyRound } from "lucide-react";

export function LoginForm() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true); setError(null);
    const fd = new FormData(e.currentTarget);
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ email: fd.get("email"), password: fd.get("password") }),
    });
    setBusy(false);
    if (!res.ok) { setError("Wrong email or password — or your account has no password set yet."); return; }
    router.push("/"); router.refresh();
  }

  return (
    <form onSubmit={onSubmit} className="space-y-3">
      {error && (
        <p className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">{error}</p>
      )}
      {/* keep the exact input markup from the current page.tsx */}
      <div>
        <label className="mb-1 block text-xs font-medium text-neutral-400">Email</label>
        <input name="email" type="email" required autoComplete="email" placeholder="you@klypup.com"
          className="w-full rounded-lg border border-white/10 bg-white/10 px-3 py-2 text-sm text-white outline-none placeholder:text-neutral-500 focus:border-brand-500" />
      </div>
      <div>
        <label className="mb-1 block text-xs font-medium text-neutral-400">Password</label>
        <input name="password" type="password" required autoComplete="current-password" placeholder="••••••••"
          className="w-full rounded-lg border border-white/10 bg-white/10 px-3 py-2 text-sm text-white outline-none placeholder:text-neutral-500 focus:border-brand-500" />
      </div>
      <button disabled={busy} className="btn w-full bg-brand-600 text-white hover:bg-brand-700">
        <KeyRound className="h-4 w-4" /> {busy ? "Signing in…" : "Sign in"}
      </button>
    </form>
  );
}
```
Rewrite `frontend/src/app/login/page.tsx`: drop `auth`/`signIn`/`entraEnabled` imports and the server action; keep the outer layout/branding JSX; render `<LoginForm />` where the `<form>` was; remove the Microsoft button block (returns with Integrations in Phase 2); drop the session-redirect (middleware handles routing; optionally keep a redirect if `pulse_session` cookie exists via `cookies()`).

- [ ] **Step 4: App layout → `/api/me` + logout**

In `frontend/src/app/(app)/layout.tsx`: delete the `db`/`schema`/`rbac`/`signOut` imports and the pending-proposal queries (`layout.tsx:25-47`); replace with:
```tsx
import { getMe } from "@/lib/api";
// inside the component:
const { user: me, isManager: manager, pendingProposals } = await getMe();
```
`me.name`, `me.roleTitle`, `manager`, `pendingProposals` keep the same JSX usages. Replace the sign-out form action with a cookie deletion — a server action calling the backend would receive `Set-Cookie` itself but never propagate it to the browser, so the action clears the (stateless JWT) cookie directly:
```tsx
<form action={async () => {
  "use server";
  const { cookies } = await import("next/headers");
  (await cookies()).delete("pulse_session");
  const { redirect } = await import("next/navigation");
  redirect("/login");
}}>
```

- [ ] **Step 5: Verify manually**

Run backend (`cd backend && .venv/bin/uvicorn app.main:app --port 8000`) against the **test DB** with the org seeded (or Neon), frontend (`cd frontend && npm run dev`). Login → dashboard loads (dashboard still uses old code until Task 21 — expect it to error if drizzle is unreachable; the login/logout/layout flow itself must work).

- [ ] **Step 6: Commit** `feat(frontend): cookie auth via backend (login, middleware, layout)`

---

### Task 21: Frontend — rewire all reads + proxy all server actions

**Files:**
- Rewrite: `frontend/src/app/actions.ts`, `frontend/src/app/admin-actions.ts`, `frontend/src/app/ai-actions.ts` (thin proxies; signatures preserved so all form wiring stays untouched)
- Modify: every page under `frontend/src/app/(app)/` + `frontend/src/app/api/export/tracker/route.ts`

- [ ] **Step 1: Rewrite `actions.ts` as proxies** (same exported names; FormData in → API call out; keep `revalidatePath` behavior). Pattern — apply to every action:

```ts
"use server";
import { revalidatePath } from "next/cache";
import { api } from "@/lib/api";

function revalidateAll() {
  for (const p of ["/", "/tracker", "/tasks", "/standups", "/team", "/assistant", "/audit"]) {
    revalidatePath(p);
  }
}
const s = (v: FormDataEntryValue | null) => {
  const x = String(v ?? "").trim();
  return x.length ? x : null;
};

export async function upsertStandup(formData: FormData) {
  await api("/api/standups", {
    method: "PUT",
    body: JSON.stringify({
      userId: s(formData.get("userId")), date: String(formData.get("date")),
      kind: String(formData.get("kind")), yesterday: s(formData.get("yesterday")),
      today: s(formData.get("today")), blockers: s(formData.get("blockers")),
    }),
  });
  revalidateAll();
}

export async function createTask(formData: FormData) {
  const title = s(formData.get("title"));
  if (!title) return;
  await api("/api/tasks", {
    method: "POST",
    body: JSON.stringify({
      userId: s(formData.get("userId")), title,
      month: s(formData.get("month")), projectId: s(formData.get("projectId")),
      startDate: s(formData.get("startDate")), endDate: s(formData.get("endDate")),
    }),
  });
  revalidateAll();
}

export async function updateTask(formData: FormData) {
  const body: Record<string, unknown> = {};
  for (const [form, key] of [["title", "title"], ["status", "status"],
    ["weeklyUpdate", "weeklyUpdate"], ["blockers", "blockers"],
    ["startDate", "startDate"], ["endDate", "endDate"]] as const) {
    if (formData.has(form)) body[key] = s(formData.get(form));
  }
  if (formData.has("percentComplete")) {
    body.percentComplete = parseInt(String(formData.get("percentComplete")), 10) || 0;
  }
  await api(`/api/tasks/${formData.get("taskId")}`, {
    method: "PATCH", body: JSON.stringify(body),
  });
  revalidateAll();
}

export async function updateManagerComment(formData: FormData) {
  await api(`/api/tasks/${formData.get("taskId")}/comment`, {
    method: "PATCH",
    body: JSON.stringify({ managerComments: s(formData.get("managerComments")) }),
  });
  revalidateAll();
}

export async function deleteTask(formData: FormData) {
  await api(`/api/tasks/${formData.get("taskId")}`, { method: "DELETE" });
  revalidateAll();
}

export async function upsertMonthlyReview(formData: FormData) {
  await api("/api/reviews", {
    method: "PUT",
    body: JSON.stringify({
      userId: String(formData.get("userId")), month: String(formData.get("month")),
      project: s(formData.get("project")), coreTasks: s(formData.get("coreTasks")),
      allocationPct: parseInt(String(formData.get("allocationPct")), 10) || 100,
      status: s(formData.get("status")) ?? "On Track",
      tasksPlanned: parseInt(String(formData.get("tasksPlanned")), 10) || 0,
      tasksCompleted: parseInt(String(formData.get("tasksCompleted")), 10) || 0,
      perfScore: s(formData.get("perfScore")) ? Number(formData.get("perfScore")) : null,
      remarks: s(formData.get("remarks")),
    }),
  });
  revalidateAll();
}

export async function copyTrackerFromPreviousMonth(formData: FormData) {
  await api("/api/reviews/copy", {
    method: "POST", body: JSON.stringify({ month: String(formData.get("month")) }),
  });
  revalidateAll();
}

export async function changeOwnPassword(formData: FormData) {
  await api("/api/me/password", {
    method: "POST",
    body: JSON.stringify({
      currentPassword: String(formData.get("currentPassword") ?? ""),
      newPassword: String(formData.get("newPassword") ?? ""),
    }),
  });
  revalidatePath("/team");
}
```

- [ ] **Step 2: Rewrite `admin-actions.ts` the same way** — `adminUpdateUser` builds a JSON body only from `formData.has(...)` fields (preserving partial-update semantics, checkbox `"on"` → boolean) and PATCHes `/api/admin/users/{id}`, returning `{ok:false,error}` on caught `Error` to keep the `AdminActionResult` contract for the auto-save UI. `adminCreateUser` → POST `/api/admin/users`; `adminCreateProject`/`adminDeleteProject` → POST/DELETE `/api/admin/projects`.

- [ ] **Step 3: Rewrite `ai-actions.ts` as proxies** — `processPastedTranscript` forwards the FormData itself (multipart, so file uploads keep working):
```ts
export async function processPastedTranscript(formData: FormData) {
  try {
    return await api<{ ok: true; transcriptId: string; proposalCount: number }>(
      "/api/assistant/transcripts", { method: "POST", body: formData });
  } catch (e) {
    return { error: e instanceof Error ? e.message : String(e) };
  } finally {
    revalidateAll();
  }
}
```
`listTeamsTranscripts(days)` → GET `/api/assistant/teams?days=`; `approveProposal`/`rejectProposal`/`reassignProposal`/`approveAllForTranscript` → corresponding POSTs; `generateTeamDigest` → POST `/api/assistant/digest` (catch → `{error}`); `importTeamsTranscript` → throw `new Error("Teams import returns with the Integrations panel (Phase 2)")`.

- [ ] **Step 4: Rewire each page's reads.** For every page: remove `db`/`schema`/`rbac` imports, fetch from the API, keep ALL JSX. Mapping (the response field names were chosen in Tasks 10–17 to match what the JSX already destructures — adapt property access where the old code used Drizzle relations like `r.user.name` → `r.userName`):

| Page | Replace queries with |
|---|---|
| `(app)/page.tsx` (dashboard) | `api("/api/dashboard?month=" + monthKey())` + `getMe()` — `stats/reviews/trend/blockers/standupsToday/recentAudit` map 1:1 to the page's computed values (`page.tsx:20-66` all disappear) |
| `(app)/standups/page.tsx` | `getMe()`, `api("/api/users")`, `api(\`/api/standups?from=${from}&to=${to}\`)` |
| `(app)/tasks/page.tsx` | `getMe()`, `api("/api/users")`, `api("/api/projects")`, `api(\`/api/tasks?month=${month}\`)` |
| `(app)/tracker/page.tsx` | `getMe()`, `api("/api/users")`, `api(\`/api/reviews?month=${month}\`)`; export button href stays `/api/reviews/export?month=…` (proxied) |
| `(app)/team/page.tsx` | `api("/api/users")` (manager/project names are inlined as `managerName`/`projectName`) |
| `(app)/team/[id]/page.tsx` | `api(\`/api/users/${id}\`)` (includes `canManage`), `api(\`/api/tasks?month=${month}&userId=${id}\`)`, `api(\`/api/reviews?month=${month}&userId=${id}\`)`, `api(\`/api/standups?from=${from}&to=${to}\`)` filtered client-side to `userId` |
| `(app)/assistant/page.tsx` | `getMe()`, `api("/api/assistant/transcripts?limit=10")`, `api("/api/assistant/proposals?status=pending")`, `api("/api/users")` (for the reassign dropdown) |
| `(app)/audit/page.tsx` | `api("/api/audit?limit=200")` |
| `(app)/admin/page.tsx` | `getMe()`, `api("/api/users")`, `api("/api/projects")` (admin gate: redirect when `!me.user.isAdmin`) |
| `api/export/tracker/route.ts` | DELETE the file — the export button now points at `/api/reviews/export?month=` directly |

Work page-by-page; after each page run `npm run typecheck` and click through it in the browser before moving on.

- [ ] **Step 5: Full manual pass**

With backend on :8000 (Neon) and frontend on :3000: log in as the seeded admin, visit every page, create/edit a task, post a standup, edit a tracker row, change a user in Admin, paste a transcript (needs AWS creds via `aws configure`), approve a proposal, generate a digest, download the xlsx export.

- [ ] **Step 6: Commit** `feat(frontend): all pages + actions rewired to backend API`

---

### Task 22: Docker compose end-to-end

**Files:**
- Create: `backend/Dockerfile`, `frontend/Dockerfile`, `backend/.dockerignore`, `frontend/.dockerignore`
- Modify: `docker-compose.yml` (root), root `.env.example`

- [ ] **Step 1: Dockerfiles**

`backend/Dockerfile`:
```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```
`backend/.dockerignore`: `.venv`, `__pycache__`, `.pytest_cache`, `tests`

`frontend/Dockerfile` (rewrites read `BACKEND_URL` when the config is evaluated at build, so it must be present as a build arg, not just at runtime):
```dockerfile
FROM node:22-slim
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ARG BACKEND_URL=http://backend:8000
ENV BACKEND_URL=$BACKEND_URL
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build
EXPOSE 3000
CMD ["npm", "run", "start"]
```
`frontend/.dockerignore`: `node_modules`, `.next`, `.env`

- [ ] **Step 2: Compose file (extend the Task 6 one)**

```yaml
services:
  backend:
    build: ./backend
    env_file: backend/.env    # DATABASE_URL (Neon), AUTH_SECRET, AWS_*, BEDROCK_MODEL_ID, FRONTEND_ORIGIN
    ports: ["8000:8000"]
  frontend:
    build: ./frontend
    env_file: frontend/.env   # BACKEND_URL (in compose: http://backend:8000)
    environment:
      BACKEND_URL: http://backend:8000   # overrides the file inside the compose network
    ports: ["3000:3000"]
    depends_on: [backend]
  db-test:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_PASSWORD: test
    ports: ["5433:5432"]
    profiles: ["test"]
```
Two separate env files (deliberate — each service manages its own config/CORS, and `frontend/.env`'s `BACKEND_URL` can later point at the deployed backend URL):
- `backend/.env.example`: `DATABASE_URL`, `AUTH_SECRET`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `BEDROCK_MODEL_ID`, `APP_TIMEZONE`, `FRONTEND_ORIGIN`, `SEED_ADMIN_PASSWORD` (no `AWS_BEARER_TOKEN_BEDROCK`, no `AUTH_MICROSOFT_*` — Microsoft returns as an Integration in Phase 2; note that in a comment)
- `frontend/.env.example`: `BACKEND_URL=http://localhost:8000` (replace the old one)

- [ ] **Step 3: Verify the full stack**

```bash
docker compose up --build backend frontend
```
Expected: http://localhost:3000 → login → dashboard with real Neon data; transcript import works if IAM keys are set in `.env`.

- [ ] **Step 4: Commit** `feat: docker-compose end-to-end (frontend + backend + test db)`

---

### Task 23: Frontend cleanup — delete the dead stack

**Files:**
- Delete: `frontend/src/auth.ts`, `frontend/src/auth.config.ts`, `frontend/src/db/` (both files), `frontend/src/lib/rbac.ts`, `frontend/src/lib/ai.ts`, `frontend/src/lib/audit.ts`, `frontend/src/lib/graph.ts`, `frontend/src/app/api/auth/[...nextauth]/route.ts`, `frontend/src/app/api/export/tracker/route.ts`, `frontend/scripts/seed.ts`, `frontend/drizzle/`, `frontend/drizzle.config.ts`
- Modify: `frontend/package.json`

- [ ] **Step 1: Delete the files, then strip dependencies**

Remove from `frontend/package.json` dependencies: `@ai-sdk/amazon-bedrock`, `@neondatabase/serverless`, `ai`, `bcryptjs`, `drizzle-orm`, `next-auth`, `xlsx`, `zod`; devDependencies: `drizzle-kit`, `tsx`, `dotenv`; scripts: `db:generate`, `db:push`, `db:seed`. Run `npm install` to update the lockfile.

- [ ] **Step 2: Verify nothing references the deleted modules**

```bash
cd frontend
grep -rn "next-auth\|drizzle\|@/db\|@/auth\|@/lib/rbac\|@/lib/ai\|bcryptjs" src/ || echo CLEAN
npm run typecheck && npm run build
```
Expected: `CLEAN`, then a passing build. Fix any stragglers (e.g., components importing `User` from `@/db/schema` — define the needed prop types locally or in `frontend/src/lib/api.ts`).

- [ ] **Step 3: Commit** `chore(frontend): remove drizzle/next-auth/bedrock stack`

---

### Task 24: Smoke e2e + docs + final verification

**Files:**
- Create: `frontend/e2e/smoke.spec.ts`, `frontend/playwright.config.ts`
- Modify: root `README.md`

- [ ] **Step 1: Minimal Playwright smoke** (runs against docker-compose or dev servers)

```bash
cd frontend && npm i -D @playwright/test && npx playwright install chromium
```
`frontend/playwright.config.ts`:
```ts
import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e",
  use: { baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000" },
});
```
`frontend/e2e/smoke.spec.ts`:
```ts
import { test, expect } from "@playwright/test";

const EMAIL = process.env.E2E_EMAIL ?? "siddhant.jaiswal@klypup.com";
const PASSWORD = process.env.E2E_PASSWORD ?? "ChangeMe123!";

test("login → dashboard → standup → logout", async ({ page }) => {
  await page.goto("/login");
  await page.fill('input[name="email"]', EMAIL);
  await page.fill('input[name="password"]', PASSWORD);
  await page.click("button:has-text('Sign in')");
  await expect(page.getByText(/Good (morning|afternoon|evening)/)).toBeVisible();

  await page.goto("/standups");
  await expect(page).toHaveURL(/standups/);

  await page.goto("/tracker");
  await expect(page).toHaveURL(/tracker/);
});

test("unauthenticated user is redirected to login", async ({ page }) => {
  await page.context().clearCookies();
  await page.goto("/tracker");
  await expect(page).toHaveURL(/login/);
});
```
Run with the stack up: `npx playwright test` → PASS.

- [ ] **Step 2: Update root `README.md`** — replace the setup section: monorepo layout, backend setup (`python -m venv` → `pip install -r requirements-dev.txt` → `alembic stamp <baseline>` for existing Neon / `upgrade head` for fresh → `uvicorn`), frontend setup, AWS auth (IAM creds via `aws configure` or env keys — bearer token removed), docker-compose usage, test commands (`pytest -m "not bedrock"`, the Saket suite, Playwright).

- [ ] **Step 3: Final verification — run EVERYTHING**

```bash
docker compose --profile test up -d db-test
cd backend && .venv/bin/pytest -v -m "not bedrock"        # all green
cd ../frontend && npm run typecheck && npm run build       # green
cd .. && docker compose up --build -d backend frontend
cd frontend && npx playwright test                         # green
```

- [ ] **Step 4: Commit** `test: smoke e2e + phase-1 docs` — Phase 1 complete. Exit criteria from the spec: full current feature set works end-to-end on local Docker against Neon; Saket privacy suite green. ✅

---

## Out of scope for this plan (per spec phases)

Phase 2+: Integrations panel + Microsoft OAuth, Calendar tab, transcript auto-fetch/classification, `meetings`/`integrations`/`transcriptChunks` tables, embeddings, chat copilot, private notes, briefs, rollups, utilization signals, APScheduler jobs. The pgvector extension is enabled (Task 5) so Phase 2 needs no DB-level prep.
