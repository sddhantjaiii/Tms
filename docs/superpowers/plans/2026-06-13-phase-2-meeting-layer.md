# Phase 2 — Meeting Layer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn Pulse's single paste-a-standup flow into a meeting layer: every transcribed meeting (pasted now, auto-fetched from a connected Microsoft account later) becomes a `meetings` row that gets classified (`standup | one_on_one | leadership | project | other`), routed to the matching extractor (standups → standup proposals, project discussions → new-project proposals), chunked, embedded into pgvector, and made searchable — all RBAC-scoped.

**Architecture:** New tables `integrations`, `meetings`, `transcript_chunks` (the last with a `vector(1024)` column). A classification Strands agent picks the meeting type; a router runs the matching extractor. Embeddings come from Bedrock Titan Text v2 in `ap-south-1` (Titan isn't available in the `ap-southeast-1` Claude region — verified), so the backend gets a separate embed region/model setting. Microsoft OAuth is env-gated: when Entra vars are unset, the Calendar tab still works via manual paste and the Integrations tab shows setup instructions; when set, a per-user delegated token (encrypted at rest with Fernet) drives a Graph client and an APScheduler sync job. All AI-real paths (classify, extract, embed, search) are testable through the manual-paste flow with no Microsoft dependency; the Graph client and OAuth are tested with mocked responses.

**Tech Stack:** FastAPI, SQLAlchemy 2.0 + Alembic, pgvector (`pgvector` Python package), Strands Agents + boto3 Bedrock (Claude for classify, Titan v2 for embed), cryptography (Fernet), httpx (Graph), APScheduler; Next.js 15 frontend.

**Spec:** `docs/superpowers/specs/2026-06-12-pulse-agent-platform-design.md` (Phase 2 row of §5, data model §3, privacy matrix §3).

**Builds on:** Phase 1 (merged, `main`). Backend has 85 passing tests; the pgvector extension is already enabled on Neon (rev `66672f358c15`) and in the test container. AWS is logged in via SSO; `botocore[crt]` is installed so the login credential provider works.

---

## Reference: what exists (Phase 1) that this plan extends

| Existing | Phase 2 use |
|---|---|
| `backend/app/db/models.py` (8 tables, `utcnow()` helper, `uuid_pk()`) | add 3 tables + `new_project` proposal kind |
| `backend/app/agents/bedrock.py` (`bedrock_model()`) | reuse for the classification agent |
| `backend/app/agents/extraction.py` (`extract_from_transcript`) | called by the standup route of the router |
| `backend/app/api/assistant.py` (`process_transcript`, `match_user`, `_apply_approval`, proposal CRUD) | the ingest pipeline grows a meeting row + classify + route + embed; approval grows a `new_project` branch |
| `backend/app/core/rbac.py` (`visible_user_ids`, `can_manage`, `is_manager`) | scope meetings, chunks, search |
| `backend/app/core/config.py` (`Settings`, `get_settings`) | add embed region/model + Microsoft + Fernet settings |
| `backend/app/core/deps.py` (`get_current_user`, `require_admin`) | guard new routers |
| `backend/app/services/audit.py`, `dates.py`, `vtt.py` | reuse |
| `backend/tests/conftest.py` (`db`, `org`, `client`, `login`) | all Phase 2 tests use these |
| `backend/tests/test_privacy_saket.py` | extend with meeting/chunk/search/integration rows |
| frontend `api()`/`getMe()`, action-proxy pattern, nav in `layout.tsx`, `TranscriptImport` component | Calendar + Integrations tabs follow the same shapes |

## Reference: Phase 2 API surface (built across Tasks 4–13)

All routes prefixed `/api`, `pulse_session` cookie auth.

| Method & path | Who | Purpose |
|---|---|---|
| `GET /api/meetings?from=&to=` | any (subtree-scoped) | calendar list: meetings owned by visible users |
| `GET /api/meetings/{id}` | owner-in-subtree | meeting detail + transcript summary + proposal count |
| `POST /api/meetings/import` (multipart: rawText/file/subject/meetingDate/attendees?) | manager | manual paste → meeting + classify + route + embed; returns `{meetingId, transcriptId, classification, proposalCount}` |
| `GET /api/search?q=&limit=` | any (subtree-scoped) | vector search over chunks from visible transcripts |
| `GET /api/integrations` | any | this user's integration rows (status only, never tokens) |
| `GET /api/integrations/microsoft/connect` | any | start OAuth (302 to Microsoft) or `{error}` when not configured |
| `GET /api/integrations/microsoft/callback?code=&state=` | any | finish OAuth, store encrypted tokens, redirect to `/integrations` |
| `DELETE /api/integrations/microsoft` | any | disconnect (delete the row) |
| `POST /api/integrations/microsoft/sync` | manager | fetch + ingest the caller's recent transcribed meetings now |

New proposal kind `new_project` (payload `{name, description, sourceMeetingSubject}`) approves into a `projects` row.

---

### Task 1: Phase 2 schema (models + migration)

**Files:**
- Modify: `backend/app/db/models.py`
- Create: `backend/alembic/versions/<hash>_phase2_meeting_layer.py` (autogenerated)
- Modify: `backend/requirements.txt` (add `pgvector>=0.3`, `cryptography>=43`, `apscheduler>=3.10`, `httpx>=0.28`)
- Test: `backend/tests/test_models_phase2.py`

- [ ] **Step 1: Install new deps**

Append to `backend/requirements.txt`:
```
pgvector>=0.3
cryptography>=43
apscheduler>=3.10
httpx>=0.28
```
Run: `cd backend && .venv/bin/pip install -r requirements.txt`

- [ ] **Step 2: Write the failing test**

`backend/tests/test_models_phase2.py`:
```python
from app.db import models

def test_phase2_tables_exist():
    t = models.Base.metadata.tables
    assert {"integrations", "meetings", "transcript_chunks"} <= set(t)

def test_meeting_columns():
    c = {col.name for col in models.Base.metadata.tables["meetings"].columns}
    assert {"owner_id", "graph_event_id", "subject", "starts_at", "attendees",
            "has_transcript", "transcript_id", "classification", "status"} <= c

def test_chunk_has_vector_and_unique_idx():
    chunks = models.Base.metadata.tables["transcript_chunks"]
    names = {col.name for col in chunks.columns}
    assert {"transcript_id", "chunk_idx", "text", "embedding", "meta"} <= names

def test_integration_columns():
    c = {col.name for col in models.Base.metadata.tables["integrations"].columns}
    assert {"user_id", "provider", "access_token_enc", "refresh_token_enc",
            "scopes", "status", "expires_at"} <= c
```

- [ ] **Step 3: Run — expect fail** (`ModuleNotFoundError`/KeyError): `cd backend && .venv/bin/pytest tests/test_models_phase2.py -v`

- [ ] **Step 4: Add the models** to `backend/app/db/models.py`. Add this import near the top (after the existing `from sqlalchemy.dialects.postgresql import JSONB, UUID`):
```python
from pgvector.sqlalchemy import Vector
```
Append these classes at the end of the file (before the `MONTHLY_STATUSES` constants):
```python
class Integration(Base):
    __tablename__ = "integrations"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    provider: Mapped[str] = mapped_column(Text, nullable=False)  # 'microsoft'
    access_token_enc: Mapped[str | None] = mapped_column(Text)
    refresh_token_enc: Mapped[str | None] = mapped_column(Text)
    scopes: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="connected",
                                        server_default="connected")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    __table_args__ = (UniqueConstraint("user_id", "provider",
                                       name="integration_user_provider_idx"),)


class Meeting(Base):
    __tablename__ = "meetings"
    id: Mapped[uuid.UUID] = uuid_pk()
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    graph_event_id: Mapped[str | None] = mapped_column(Text)
    subject: Mapped[str | None] = mapped_column(Text)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime)
    attendees: Mapped[list | None] = mapped_column(JSONB)  # ["Name", ...]
    has_transcript: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False,
                                                 server_default=text("false"))
    transcript_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("transcripts.id", ondelete="SET NULL"))
    classification: Mapped[str | None] = mapped_column(Text)  # standup|one_on_one|leadership|project|other
    source: Mapped[str] = mapped_column(Text, nullable=False, default="manual",
                                        server_default="manual")  # manual | graph
    status: Mapped[str] = mapped_column(Text, nullable=False, default="new",
                                        server_default="new")  # new | processed
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    owner: Mapped[User] = relationship()
    transcript: Mapped["Transcript | None"] = relationship()
    __table_args__ = (
        UniqueConstraint("owner_id", "graph_event_id", name="meeting_owner_graphevent_idx"),
        Index("meetings_owner_starts_idx", "owner_id", "starts_at"),
    )


class TranscriptChunk(Base):
    __tablename__ = "transcript_chunks"
    id: Mapped[uuid.UUID] = uuid_pk()
    transcript_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("transcripts.id", ondelete="CASCADE"), nullable=False)
    chunk_idx: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding = mapped_column(Vector(1024))
    meta: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    __table_args__ = (
        UniqueConstraint("transcript_id", "chunk_idx", name="chunk_transcript_idx_idx"),
    )
```
Note: the `meeting_owner_graphevent_idx` unique constraint allows many manual meetings per user only if `graph_event_id` is NULL — Postgres treats NULLs as distinct, so multiple manual (NULL) rows per owner are fine; synced rows dedupe on the real event id.

- [ ] **Step 5: Generate the migration against a scratch DB** (the test container is on :5433):
```bash
cd backend
export DATABASE_URL=postgresql://postgres:test@localhost:5433/postgres AUTH_SECRET=x
.venv/bin/alembic upgrade head    # bring scratch DB to phase-1 head first (creates alembic_version if missing)
.venv/bin/alembic revision --autogenerate -m "phase2 meeting layer"
```
If the scratch DB already has Phase-1 tables from the test suite (created via `Base.metadata.create_all`, not Alembic), `alembic upgrade head` may fail "relation already exists". In that case run autogenerate against a fresh throwaway container on :5435:
```bash
docker run -d --name p2-mig -e POSTGRES_PASSWORD=test -p 5435:5432 pgvector/pgvector:pg16
sleep 4
DATABASE_URL=postgresql://postgres:test@localhost:5435/postgres AUTH_SECRET=x .venv/bin/alembic upgrade head
DATABASE_URL=postgresql://postgres:test@localhost:5435/postgres AUTH_SECRET=x .venv/bin/alembic revision --autogenerate -m "phase2 meeting layer"
DATABASE_URL=postgresql://postgres:test@localhost:5435/postgres AUTH_SECRET=x .venv/bin/alembic upgrade head
docker rm -f p2-mig
unset DATABASE_URL AUTH_SECRET
```
Open the generated migration; confirm it creates exactly `integrations`, `meetings`, `transcript_chunks` with their constraints/indexes and the `embedding` column as `Vector(1024)` (the migration head should import `from pgvector.sqlalchemy import Vector` — if autogenerate omitted the import, add it at the top of the migration file). Nothing else should change.

- [ ] **Step 6: Run tests — pass.** `.venv/bin/pytest tests/test_models_phase2.py -v` and full `.venv/bin/pytest -q -m "not bedrock"` (the conftest `create_all` now builds the new tables too; existing 85 + new = 89 expected).

- [ ] **Step 7: Commit** `feat(backend): phase 2 schema — integrations, meetings, transcript_chunks (pgvector)`

---

### Task 2: Settings for embeddings, Microsoft, and token crypto

**Files:**
- Modify: `backend/app/core/config.py`, `backend/.env.example`
- Create: `backend/app/core/crypto.py`
- Test: `backend/tests/test_crypto.py`

- [ ] **Step 1: Write the failing test**

`backend/tests/test_crypto.py`:
```python
from app.core.crypto import encrypt, decrypt

def test_roundtrip():
    token = "ya29.secret-graph-token"
    enc = encrypt(token)
    assert enc != token
    assert decrypt(enc) == token

def test_decrypt_none_is_none():
    assert decrypt(None) is None
    assert encrypt(None) is None
```

- [ ] **Step 2: Run — expect fail.**

- [ ] **Step 3: Add settings.** In `backend/app/core/config.py`, add these fields to `Settings` (after `BEDROCK_MODEL_ID`):
```python
    BEDROCK_EMBED_REGION: str = "ap-south-1"  # Titan not in ap-southeast-1
    BEDROCK_EMBED_MODEL_ID: str = "amazon.titan-embed-text-v2:0"
    # Microsoft Entra (optional — Integrations tab gates on these)
    AUTH_MICROSOFT_ENTRA_ID_ID: str = ""
    AUTH_MICROSOFT_ENTRA_ID_SECRET: str = ""
    AUTH_MICROSOFT_ENTRA_ID_ISSUER: str = ""  # https://login.microsoftonline.com/<tenant>/v2.0
    PUBLIC_BASE_URL: str = "http://localhost:3000"  # OAuth redirect base
```
Add a helper method to `Settings`:
```python
    @property
    def microsoft_enabled(self) -> bool:
        return bool(self.AUTH_MICROSOFT_ENTRA_ID_ID and self.AUTH_MICROSOFT_ENTRA_ID_SECRET
                    and self.AUTH_MICROSOFT_ENTRA_ID_ISSUER)
```

- [ ] **Step 4: Implement `backend/app/core/crypto.py`** — Fernet key derived from `AUTH_SECRET` so no extra secret to manage:
```python
import base64
import hashlib
from cryptography.fernet import Fernet
from app.core.config import get_settings


def _fernet() -> Fernet:
    # derive a stable 32-byte urlsafe-base64 key from AUTH_SECRET
    digest = hashlib.sha256(get_settings().AUTH_SECRET.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt(value: str | None) -> str | None:
    if value is None:
        return None
    return _fernet().encrypt(value.encode()).decode()


def decrypt(value: str | None) -> str | None:
    if value is None:
        return None
    return _fernet().decrypt(value.encode()).decode()
```

- [ ] **Step 5: Update `backend/.env.example`** — append (keep existing keys):
```
# AI embeddings (Titan v2 — separate region; not available in the Claude region)
BEDROCK_EMBED_REGION="ap-south-1"
BEDROCK_EMBED_MODEL_ID="amazon.titan-embed-text-v2:0"

# OPTIONAL — Microsoft 365 connect (Integrations tab). Leave blank to disable.
AUTH_MICROSOFT_ENTRA_ID_ID=""
AUTH_MICROSOFT_ENTRA_ID_SECRET=""
AUTH_MICROSOFT_ENTRA_ID_ISSUER=""   # https://login.microsoftonline.com/TENANT_ID/v2.0
PUBLIC_BASE_URL="http://localhost:3000"
```

- [ ] **Step 6: Run tests — pass. Commit** `feat(backend): embed/Microsoft settings + Fernet token crypto`

---

### Task 3: Embeddings service

**Files:**
- Create: `backend/app/agents/embeddings.py`
- Test: `backend/tests/test_embeddings_smoke.py`

- [ ] **Step 1: Implement `backend/app/agents/embeddings.py`** — direct Bedrock `invoke_model` (embeddings are not an Agent):
```python
import json
import boto3
from app.core.config import get_settings

_DIM = 1024


def _client():
    s = get_settings()
    return boto3.Session(region_name=s.BEDROCK_EMBED_REGION).client("bedrock-runtime")


def embed_text(text: str) -> list[float]:
    """One Titan v2 embedding (1024-dim, normalized)."""
    s = get_settings()
    body = json.dumps({"inputText": text[:8000], "dimensions": _DIM, "normalize": True})
    resp = _client().invoke_model(modelId=s.BEDROCK_EMBED_MODEL_ID, body=body)
    return json.loads(resp["body"].read())["embedding"]


def embed_batch(texts: list[str]) -> list[list[float]]:
    # Titan v2 has no batch endpoint; call per-text (chunk counts are small per meeting)
    return [embed_text(t) for t in texts]


def chunk_text(text: str, target_chars: int = 1200, overlap: int = 150) -> list[str]:
    """Split on line boundaries into ~target_chars chunks with small overlap."""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    chunks: list[str] = []
    cur: list[str] = []
    size = 0
    for ln in lines:
        cur.append(ln)
        size += len(ln) + 1
        if size >= target_chars:
            chunks.append("\n".join(cur))
            # carry overlap: keep trailing lines up to `overlap` chars
            keep, ksize = [], 0
            for back in reversed(cur):
                if ksize >= overlap:
                    break
                keep.insert(0, back)
                ksize += len(back) + 1
            cur, size = keep, ksize
    if cur:
        chunks.append("\n".join(cur))
    return chunks or ([text.strip()] if text.strip() else [])
```

- [ ] **Step 2: Unit-test the pure function + gated smoke test**

`backend/tests/test_embeddings_smoke.py`:
```python
import os
import pytest
from app.agents.embeddings import chunk_text

def test_chunk_text_splits_and_returns_nonempty():
    text = "\n".join(f"line number {i} with some words" for i in range(200))
    chunks = chunk_text(text, target_chars=300, overlap=50)
    assert len(chunks) > 1
    assert all(c.strip() for c in chunks)

def test_chunk_text_short_input_single_chunk():
    assert chunk_text("just one line") == ["just one line"]

needs_aws = pytest.mark.skipif(
    not (os.environ.get("AWS_ACCESS_KEY_ID") or os.environ.get("AWS_PROFILE")),
    reason="no AWS credentials in env")

@needs_aws
@pytest.mark.bedrock
def test_embed_text_returns_1024():
    from app.agents.embeddings import embed_text
    v = embed_text("Pulse standup: finished the eval suite.")
    assert len(v) == 1024
    assert isinstance(v[0], float)
```

- [ ] **Step 3: Run — `chunk_text` tests pass** (`.venv/bin/pytest tests/test_embeddings_smoke.py -m "not bedrock" -v`). With AWS creds: `AWS_PROFILE=default .venv/bin/pytest tests/test_embeddings_smoke.py -m bedrock -v` → the embed test passes (uses `ap-south-1`).

- [ ] **Step 4: Commit** `feat(backend): Titan v2 embeddings service + chunker`

---

### Task 4: Search endpoint (RBAC-scoped vector search)

**Files:**
- Create: `backend/app/api/search.py`, `backend/app/services/chunks.py`
- Modify: `backend/app/main.py` (register router)
- Test: `backend/tests/test_search.py`

- [ ] **Step 1: Implement the chunk-write + search helpers** `backend/app/services/chunks.py`:
```python
import uuid
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from app.agents.embeddings import chunk_text, embed_batch, embed_text
from app.db.models import Transcript, TranscriptChunk


def embed_transcript(db: Session, transcript: Transcript) -> int:
    """Chunk + embed a transcript's raw text; replace any existing chunks."""
    db.query(TranscriptChunk).filter(
        TranscriptChunk.transcript_id == transcript.id).delete()
    pieces = chunk_text(transcript.raw_text)
    if not pieces:
        return 0
    vectors = embed_batch(pieces)
    for i, (piece, vec) in enumerate(zip(pieces, vectors)):
        db.add(TranscriptChunk(transcript_id=transcript.id, chunk_idx=i, text=piece,
                               embedding=vec, meta={"subject": transcript.meeting_subject}))
    return len(pieces)


def search_chunks(db: Session, query: str, transcript_ids: list[uuid.UUID],
                  limit: int = 8) -> list[dict]:
    """Cosine-distance search over chunks belonging to the given transcripts."""
    if not transcript_ids:
        return []
    qvec = embed_text(query)
    rows = db.execute(
        select(TranscriptChunk, Transcript)
        .join(Transcript, Transcript.id == TranscriptChunk.transcript_id)
        .where(TranscriptChunk.transcript_id.in_(transcript_ids))
        .order_by(TranscriptChunk.embedding.cosine_distance(qvec))
        .limit(limit)
    ).all()
    return [{
        "transcriptId": str(ch.transcript_id), "chunkIdx": ch.chunk_idx,
        "text": ch.text, "subject": tr.meeting_subject,
        "meetingDate": tr.meeting_date.isoformat(),
    } for ch, tr in rows]
```

- [ ] **Step 2: Write the failing test** (manual embed via fake vectors — no AWS in CI)

`backend/tests/test_search.py`:
```python
import pytest
from datetime import date
from tests.conftest import login

@pytest.fixture
def fake_embed(monkeypatch):
    # deterministic 1024-dim vectors keyed by keyword presence
    def vec_for(t: str):
        base = [0.0] * 1024
        base[0] = 1.0 if "migration" in t.lower() else 0.0
        base[1] = 1.0 if "eval" in t.lower() else 0.0
        base[2] = 0.1
        return base
    monkeypatch.setattr("app.services.chunks.embed_batch",
                        lambda texts: [vec_for(t) for t in texts])
    monkeypatch.setattr("app.services.chunks.embed_text", vec_for)

def _seed_transcript_with_chunks(db, uploader, subject, body):
    from app.db.models import Transcript
    from app.services.chunks import embed_transcript
    t = Transcript(uploader_id=uploader.id, meeting_date=date(2026, 6, 13),
                   raw_text=body, meeting_subject=subject)
    db.add(t); db.flush()
    embed_transcript(db, t); db.flush()
    return t

def test_search_returns_relevant_chunk(client, org, db, fake_embed):
    _seed_transcript_with_chunks(db, org["siddhant"], "Standup",
                                 "Shivam finished the CI/CD migration today.")
    login(client, "siddhant")
    res = client.get("/api/search?q=what about the migration").json()
    assert res and "migration" in res[0]["text"].lower()

def test_search_is_subtree_scoped(client, org, db, fake_embed):
    # transcript uploaded by siddhant (saket's manager) — saket must NOT see it
    _seed_transcript_with_chunks(db, org["siddhant"], "Standup",
                                 "Secret eval results discussed.")
    login(client, "saket")
    assert client.get("/api/search?q=eval").json() == []

def test_search_empty_query_400(client, org, fake_embed):
    login(client, "siddhant")
    assert client.get("/api/search?q=").status_code == 422  # missing/empty query
```

- [ ] **Step 3: Implement `backend/app/api/search.py`:**
```python
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.deps import get_current_user, get_db
from app.core.rbac import visible_user_ids
from app.db.models import Transcript, User
from app.services.chunks import search_chunks

router = APIRouter(prefix="/api", tags=["search"])


@router.get("/search")
def search(q: str = Query(min_length=1), limit: int = 8,
           db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    ids = visible_user_ids(db, me)
    tids = list(db.execute(
        select(Transcript.id).where(Transcript.uploader_id.in_(ids))).scalars())
    return search_chunks(db, q, tids, min(limit, 25))
```
Register in `main.py` (`from app.api import search; app.include_router(search.router)`).

- [ ] **Step 4: Run — pass** (`.venv/bin/pytest tests/test_search.py -v`). Then full suite `-m "not bedrock"`.

- [ ] **Step 5: Commit** `feat(backend): RBAC-scoped pgvector search over transcript chunks`

---

### Task 5: Classification agent

**Files:**
- Create: `backend/app/agents/classify.py`
- Test: `backend/tests/test_classify_smoke.py`

- [ ] **Step 1: Implement `backend/app/agents/classify.py`:**
```python
from typing import Literal
from pydantic import BaseModel, Field
from strands import Agent
from app.agents.bedrock import bedrock_model

MeetingType = Literal["standup", "one_on_one", "leadership", "project", "other"]


class Classification(BaseModel):
    classification: MeetingType = Field(
        description="The single best-fit meeting type")
    reason: str = Field(description="One short sentence justifying the choice")


SYSTEM = """You classify an internal IT-team meeting from its title, attendees, and a content snippet.
Types:
- standup: a recurring daily/team sync where members report yesterday/today/blockers.
- one_on_one: a 1:1 between exactly two people, usually a manager and a report.
- leadership: a meeting whose attendees are mostly leads/executives (strategy, planning, cross-team).
- project: a discussion focused on a specific project's scope, design, or kickoff — may introduce NEW work.
- other: anything that fits none of the above.
Pick exactly one. Be decisive."""


def classify_meeting(subject: str, attendees: list[str], snippet: str) -> Classification:
    agent = Agent(model=bedrock_model(), system_prompt=SYSTEM, callback_handler=None)
    prompt = (f"Subject: {subject or '(none)'}\n"
              f"Attendees: {', '.join(attendees) or '(unknown)'}\n"
              f"Transcript snippet:\n{snippet[:4000]}")
    return agent.structured_output(Classification, prompt)
```

- [ ] **Step 2: Gated smoke test** `backend/tests/test_classify_smoke.py`:
```python
import os
import pytest

needs_aws = pytest.mark.skipif(
    not (os.environ.get("AWS_ACCESS_KEY_ID") or os.environ.get("AWS_PROFILE")),
    reason="no AWS credentials in env")

@needs_aws
@pytest.mark.bedrock
def test_classify_standup():
    from app.agents.classify import classify_meeting
    out = classify_meeting(
        "Morning Standup", ["Siddhant", "Saket", "Shivam"],
        "Saket: yesterday I finished the eval suite. Today fine-tuning. Shivam: CI/CD done, blocked on VPC.")
    assert out.classification == "standup"

@needs_aws
@pytest.mark.bedrock
def test_classify_project():
    from app.agents.classify import classify_meeting
    out = classify_meeting(
        "New Analytics Dashboard kickoff", ["Siddhant", "Priti"],
        "We're starting a brand new analytics dashboard project. Scope: realtime metrics, owner Siddhant.")
    assert out.classification in ("project", "leadership")
```

- [ ] **Step 3: Run** `-m "not bedrock"` (collects, nothing runs here), and with creds `-m bedrock` → both classify tests pass.

- [ ] **Step 4: Commit** `feat(backend): meeting classification agent`

---

### Task 6: New-project extraction + `new_project` proposal approval

**Files:**
- Create: `backend/app/agents/project_extract.py`
- Modify: `backend/app/api/assistant.py` (`_apply_approval` gains a `new_project` branch)
- Test: `backend/tests/test_new_project.py`

- [ ] **Step 1: Implement `backend/app/agents/project_extract.py`:**
```python
from pydantic import BaseModel, Field
from strands import Agent
from app.agents.bedrock import bedrock_model


class DetectedProject(BaseModel):
    isNewProject: bool = Field(description="True only if a clearly NEW project/initiative was introduced")
    name: str = Field(default="", description="Concise project name (empty if none)")
    description: str = Field(default="", description="1-2 sentence scope (empty if none)")


SYSTEM = ("You read a project-discussion transcript and decide whether it introduces a "
          "genuinely NEW project or initiative (not an update to existing work). "
          "Only set isNewProject=true when a new, named piece of work is clearly being kicked off.")


def detect_new_project(raw: str) -> DetectedProject:
    agent = Agent(model=bedrock_model(), system_prompt=SYSTEM, callback_handler=None)
    return agent.structured_output(DetectedProject, f"Transcript:\n\n{raw[:30000]}")
```

- [ ] **Step 2: Write the failing test** (`new_project` approval creates a Project)

`backend/tests/test_new_project.py`:
```python
from datetime import date
from tests.conftest import login

def test_approve_new_project_creates_project(client, org, db):
    from app.db.models import AiProposal, Transcript, Project
    from sqlalchemy import select
    t = Transcript(uploader_id=org["siddhant"].id, meeting_date=date(2026, 6, 13),
                   raw_text="kickoff", kind="other")
    db.add(t); db.flush()
    p = AiProposal(transcript_id=t.id, user_id=org["siddhant"].id, kind="new_project",
                   payload={"name": "Analytics Dashboard",
                            "description": "Realtime metrics dashboard.",
                            "sourceMeetingSubject": "Kickoff"})
    db.add(p); db.flush()
    login(client, "siddhant")
    res = client.post(f"/api/assistant/proposals/{p.id}/approve")
    assert res.status_code == 200
    proj = db.execute(select(Project).where(Project.name == "Analytics Dashboard")).scalar_one_or_none()
    assert proj is not None and "Realtime" in (proj.description or "")

def test_approve_new_project_duplicate_name_is_ok(client, org, db):
    from app.db.models import AiProposal, Transcript, Project
    db.add(Project(name="Existing Proj")); db.flush()
    t = Transcript(uploader_id=org["siddhant"].id, meeting_date=date(2026, 6, 13), raw_text="x")
    db.add(t); db.flush()
    p = AiProposal(transcript_id=t.id, user_id=org["siddhant"].id, kind="new_project",
                   payload={"name": "Existing Proj", "description": "dup"})
    db.add(p); db.flush()
    login(client, "siddhant")
    # must not 500 on the unique-name collision — proposal still resolves
    assert client.post(f"/api/assistant/proposals/{p.id}/approve").status_code == 200
```

- [ ] **Step 3: Add the `new_project` branch** in `backend/app/api/assistant.py`'s `_apply_approval`. The function currently ends its `if/elif/else` over `p.kind`. Insert a branch BEFORE the final `else` (so `new_task` stays the catch-all only for task kinds). Change the structure: replace the opening of the kind dispatch so `new_project` is handled explicitly. Add this branch right after the `task_update` `elif`:
```python
    elif p.kind == "new_project":
        from sqlalchemy import select as _select
        from app.db.models import Project
        name = (payload.get("name") or "").strip()
        if name:
            exists = db.execute(_select(Project).where(Project.name == name)).scalar_one_or_none()
            if not exists:
                db.add(Project(name=name, description=payload.get("description"),
                               owner_id=p.user_id))
        # if name missing or already exists, approving just resolves the proposal
```
Leave the existing `else` (new_task / unmatched task_update) unchanged — `new_project` now never falls into it.

- [ ] **Step 4: Run — pass.** `.venv/bin/pytest tests/test_new_project.py -v` then full `-m "not bedrock"`.

- [ ] **Step 5: Commit** `feat(backend): new_project proposal kind + project-detection agent`

---

### Task 7: Meeting ingest pipeline (manual paste → meeting → classify → route → embed)

**Files:**
- Create: `backend/app/services/ingest.py`, `backend/app/api/meetings.py`
- Modify: `backend/app/main.py` (register meetings router)
- Test: `backend/tests/test_meetings.py`

- [ ] **Step 1: Implement the ingest service** `backend/app/services/ingest.py` — this is the shared core used by both manual import (Task 7) and Graph sync (Task 12). It reuses the Phase-1 extraction/proposal logic but adds the meeting row, classification, type routing, and embedding:
```python
import uuid
from datetime import date as date_t, datetime
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.agents.classify import classify_meeting
from app.agents.extraction import extract_from_transcript
from app.agents.project_extract import detect_new_project
from app.api.assistant import match_user  # reuse the fuzzy matcher
from app.core.rbac import visible_user_ids
from app.db.models import AiProposal, Meeting, Task, Transcript, User, utcnow
from app.services.chunks import embed_transcript
from app.services.dates import month_key


def ingest_transcript(db: Session, *, owner: User, raw_text: str, subject: str,
                      meeting_date: date_t, attendees: list[str] | None = None,
                      source: str = "manual", graph_event_id: str | None = None,
                      starts_at: datetime | None = None) -> dict:
    """Create meeting+transcript, classify, route extraction, embed. Returns summary dict.
    `owner` scopes which members the extractor maps speakers to (their subtree)."""
    members = db.execute(
        select(User).where(User.id.in_(visible_user_ids(db, owner)), User.active)
    ).scalars().all()

    cls = classify_meeting(subject, attendees or [m.name for m in members], raw_text)
    # transcript.kind: standup keeps morning/evening semantics; others store the class
    tkind = "morning" if cls.classification == "standup" else cls.classification
    transcript = Transcript(uploader_id=owner.id, meeting_subject=subject,
                            meeting_date=meeting_date, kind=tkind, source=source,
                            raw_text=raw_text)
    db.add(transcript); db.flush()

    meeting = Meeting(owner_id=owner.id, graph_event_id=graph_event_id, subject=subject,
                      starts_at=starts_at, attendees=attendees,
                      has_transcript=True, transcript_id=transcript.id,
                      classification=cls.classification, source=source, status="processed")
    db.add(meeting)

    proposals: list[AiProposal] = []
    if cls.classification == "standup":
        member_tasks = db.execute(
            select(Task).where(Task.user_id.in_([m.id for m in members]),
                               Task.month == month_key(meeting_date))).scalars().all()
        # build (member,title) list for the extractor
        title_by = {t.id: t for t in member_tasks}
        ex = extract_from_transcript(
            raw_text, "morning", [m.name for m in members],
            [{"member": next((m.name for m in members if m.id == t.user_id), ""),
              "title": t.title} for t in member_tasks])
        for entry in ex.entries:
            if not (entry.yesterday or entry.today or entry.blockers):
                continue
            proposals.append(AiProposal(
                transcript_id=transcript.id, user_id=match_user(entry.memberName, members),
                kind="standup",
                payload={"memberName": entry.memberName, "yesterday": entry.yesterday,
                         "today": entry.today, "blockers": entry.blockers}))
        for tu in ex.taskUpdates:
            uid = match_user(tu.memberName, members)
            cands = [t for t in member_tasks if not uid or t.user_id == uid]
            tl = tu.taskTitle.lower()
            matched = next((t for t in cands if t.title.lower() == tl), None) or \
                next((t for t in cands if tl in t.title.lower() or t.title.lower() in tl), None)
            proposals.append(AiProposal(
                transcript_id=transcript.id, user_id=uid, kind="task_update",
                payload={"memberName": tu.memberName, "taskTitle": tu.taskTitle,
                         "matchedTaskId": str(matched.id) if matched else None,
                         "newStatus": tu.newStatus, "percentComplete": tu.percentComplete,
                         "update": tu.update, "blockers": tu.blockers}))
        for nt in ex.newTasks:
            proposals.append(AiProposal(
                transcript_id=transcript.id, user_id=match_user(nt.memberName, members),
                kind="new_task",
                payload={"memberName": nt.memberName, "taskTitle": nt.taskTitle,
                         "note": nt.note}))
        transcript.summary = ex.summary
    elif cls.classification == "project":
        dp = detect_new_project(raw_text)
        if dp.isNewProject and dp.name:
            proposals.append(AiProposal(
                transcript_id=transcript.id, user_id=owner.id, kind="new_project",
                payload={"name": dp.name, "description": dp.description,
                         "sourceMeetingSubject": subject}))
        transcript.summary = dp.description or None

    if proposals:
        db.add_all(proposals)
    transcript.processed_at = utcnow()
    db.flush()
    n_chunks = embed_transcript(db, transcript)
    db.flush()
    return {"meetingId": str(meeting.id), "transcriptId": str(transcript.id),
            "classification": cls.classification, "proposalCount": len(proposals),
            "chunkCount": n_chunks}
```
Note: `embed_transcript` calls Bedrock; in tests it is monkeypatched.

- [ ] **Step 2: Implement `backend/app/api/meetings.py`:**
```python
import uuid
from datetime import date as date_t, datetime
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, joinedload
from app.core.deps import get_current_user, get_db
from app.core.rbac import is_manager, visible_user_ids
from app.db.models import AiProposal, Meeting, Transcript, User
from app.services.audit import log_audit
from app.services.dates import today_key
from app.services.ingest import ingest_transcript
from app.services.vtt import vtt_to_text
import re

router = APIRouter(prefix="/api", tags=["meetings"])


@router.get("/meetings")
def list_meetings(date_from: date_t | None = None, date_to: date_t | None = None,
                  db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    ids = visible_user_ids(db, me)
    q = (select(Meeting).options(joinedload(Meeting.owner))
         .where(Meeting.owner_id.in_(ids)).order_by(desc(Meeting.created_at)).limit(100))
    rows = db.execute(q).scalars().all()
    return [{
        "id": str(m.id), "subject": m.subject, "ownerName": m.owner.name,
        "startsAt": m.starts_at.isoformat() if m.starts_at else None,
        "classification": m.classification, "hasTranscript": m.has_transcript,
        "transcriptId": str(m.transcript_id) if m.transcript_id else None,
        "source": m.source, "status": m.status,
    } for m in rows]


@router.post("/meetings/import")
async def import_meeting(
    rawText: str = Form(default=""), subject: str = Form(default="Meeting"),
    meetingDate: str = Form(default=""), attendees: str = Form(default=""),
    file: UploadFile | None = File(default=None),
    db: Session = Depends(get_db), me: User = Depends(get_current_user),
):
    if not is_manager(db, me):
        raise HTTPException(403, "Manager access required")
    raw = rawText.strip()
    if not raw and file is not None:
        raw = (await file.read()).decode("utf-8", errors="replace").strip()
    if not raw:
        raise HTTPException(400, "Paste a transcript or attach a .vtt/.txt file.")
    if re.search(r"^WEBVTT", raw, re.I | re.M) or "-->" in raw:
        raw = vtt_to_text(raw)
    mdate = date_t.fromisoformat(meetingDate) if meetingDate else today_key()
    att = [a.strip() for a in attendees.split(",") if a.strip()] or None
    try:
        result = ingest_transcript(db, owner=me, raw_text=raw, subject=subject,
                                   meeting_date=mdate, attendees=att, source="manual")
    except Exception as e:
        db.rollback()
        raise HTTPException(502, f"Meeting processing failed — check AWS access. {str(e)[:300]}")
    db.commit()
    log_audit(db, actor=me, action="meeting.import", entity="meeting",
              entity_id=result["meetingId"],
              detail={"classification": result["classification"],
                      "proposals": result["proposalCount"]})
    return result


@router.get("/meetings/{meeting_id}")
def get_meeting(meeting_id: uuid.UUID, db: Session = Depends(get_db),
                me: User = Depends(get_current_user)):
    m = db.get(Meeting, meeting_id)
    if not m or m.owner_id not in set(visible_user_ids(db, me)):
        raise HTTPException(404, "Not found")
    pc = db.execute(select(func.count()).select_from(AiProposal)
                    .where(AiProposal.transcript_id == m.transcript_id)).scalar_one() \
        if m.transcript_id else 0
    summary = None
    if m.transcript_id:
        tr = db.get(Transcript, m.transcript_id)
        summary = tr.summary if tr else None
    return {"id": str(m.id), "subject": m.subject, "classification": m.classification,
            "startsAt": m.starts_at.isoformat() if m.starts_at else None,
            "attendees": m.attendees, "summary": summary,
            "transcriptId": str(m.transcript_id) if m.transcript_id else None,
            "proposalCount": pc, "source": m.source, "status": m.status}
```
Register in `main.py`.

- [ ] **Step 3: Write the failing test** (classify/extract/embed monkeypatched)

`backend/tests/test_meetings.py`:
```python
import pytest
from tests.conftest import login
from app.agents.classify import Classification
from app.agents.extraction import StandupExtraction, StandupEntry, NewTaskOut
from app.agents.project_extract import DetectedProject

@pytest.fixture
def fake_ai(monkeypatch):
    monkeypatch.setattr("app.services.ingest.classify_meeting",
                        lambda subject, att, snip: Classification(
                            classification="standup", reason="x"))
    monkeypatch.setattr("app.services.ingest.extract_from_transcript",
                        lambda *a, **k: StandupExtraction(
                            summary="s",
                            entries=[StandupEntry(memberName="Saket", yesterday="eval",
                                                  today="ft", blockers="")],
                            taskUpdates=[], newTasks=[NewTaskOut(memberName="Saket",
                                                                 taskTitle="New thing")]))
    monkeypatch.setattr("app.services.ingest.detect_new_project",
                        lambda raw: DetectedProject(isNewProject=False))
    monkeypatch.setattr("app.services.chunks.embed_batch",
                        lambda texts: [[0.1] * 1024 for _ in texts])

def imp(client, **kw):
    body = {"rawText": "Saket: did eval, doing fine-tuning", "subject": "Standup",
            "meetingDate": "2026-06-13"} | kw
    return client.post("/api/meetings/import", data=body, files={"file": ("e.txt", b"")})

def test_member_cannot_import(client, org, fake_ai):
    login(client, "saket")
    assert imp(client).status_code == 403

def test_import_creates_meeting_classified_with_proposals(client, org, fake_ai):
    login(client, "siddhant")
    res = imp(client).json()
    assert res["classification"] == "standup"
    assert res["proposalCount"] == 2  # 1 standup + 1 new task
    assert res["chunkCount"] >= 1
    meetings = client.get("/api/meetings").json()
    assert meetings and meetings[0]["classification"] == "standup"
    assert meetings[0]["hasTranscript"] is True

def test_meeting_detail_scoped(client, org, fake_ai):
    login(client, "siddhant")
    mid = imp(client).json()["meetingId"]
    assert client.get(f"/api/meetings/{mid}").status_code == 200
    login(client, "saket")
    assert client.get(f"/api/meetings/{mid}").status_code == 404

def test_project_meeting_makes_new_project_proposal(client, org, monkeypatch, fake_ai):
    monkeypatch.setattr("app.services.ingest.classify_meeting",
                        lambda s, a, sn: Classification(classification="project", reason="x"))
    monkeypatch.setattr("app.services.ingest.detect_new_project",
                        lambda raw: DetectedProject(isNewProject=True, name="Dash",
                                                    description="metrics"))
    login(client, "siddhant")
    res = imp(client, subject="Kickoff").json()
    assert res["classification"] == "project" and res["proposalCount"] == 1
    pend = client.get("/api/assistant/proposals?status=pending").json()
    assert any(p["kind"] == "new_project" for p in pend)
```

- [ ] **Step 4: Run — pass.** Watch for circular import (`ingest` imports `match_user` from `assistant`; `assistant` does not import `ingest` — safe). Full suite `-m "not bedrock"`.

- [ ] **Step 5: Commit** `feat(backend): meeting ingest pipeline (classify → route → embed) + meetings API`

---

### Task 8: Calendar tab (frontend)

**Files:**
- Create: `frontend/src/app/(app)/calendar/page.tsx`, `frontend/src/components/meeting-import.tsx`
- Modify: `frontend/src/app/(app)/layout.tsx` (add Calendar nav), `frontend/src/app/ai-actions.ts` (add `importMeeting`, `searchTranscripts`), `frontend/src/lib/types.ts` (add `ApiMeeting`, `ApiSearchHit`)
- Test: covered by Task 14 e2e

- [ ] **Step 1: Add types** to `frontend/src/lib/types.ts`:
```ts
export type ApiMeeting = {
  id: string; subject: string | null; ownerName: string; startsAt: string | null;
  classification: string | null; hasTranscript: boolean; transcriptId: string | null;
  source: string; status: string;
};
export type ApiSearchHit = {
  transcriptId: string; chunkIdx: number; text: string;
  subject: string | null; meetingDate: string;
};
```

- [ ] **Step 2: Add the action proxies** to `frontend/src/app/ai-actions.ts`:
```ts
export async function importMeeting(formData: FormData) {
  try {
    return await api<{ meetingId: string; classification: string; proposalCount: number }>(
      "/api/meetings/import", { method: "POST", body: formData });
  } catch (e) {
    return { error: e instanceof Error ? e.message : String(e) };
  } finally {
    for (const p of ["/calendar", "/assistant"]) revalidatePath(p);
  }
}
```
(Ensure `revalidatePath` and `api` are imported at the top — they already are for the other proxies.)

- [ ] **Step 3: Create `frontend/src/components/meeting-import.tsx`** — adapt the existing `TranscriptImport` paste form to POST `importMeeting` (drop the morning/evening selector — classification is automatic; add an optional attendees field):
```tsx
"use client";
import { useRef, useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { Loader2, Sparkles } from "lucide-react";
import { importMeeting } from "@/app/ai-actions";

export function MeetingImport() {
  const router = useRouter();
  const [result, setResult] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [processing, start] = useTransition();
  const formRef = useRef<HTMLFormElement>(null);

  return (
    <form
      ref={formRef}
      action={(fd) =>
        start(async () => {
          const res = await importMeeting(fd);
          if ("error" in res && res.error) { setError(res.error); setResult(null); return; }
          setError(null);
          const r = res as { classification: string; proposalCount: number };
          setResult(`Classified as ${r.classification} — ${r.proposalCount} proposal(s). Nothing applied until you approve.`);
          formRef.current?.reset();
          router.refresh();
        })
      }
      className="space-y-3"
    >
      <div className="flex gap-2">
        <input name="subject" placeholder="Meeting subject" className="input flex-1" />
        <input name="meetingDate" type="date" className="input w-40" />
      </div>
      <input name="attendees" placeholder="Attendees (comma-separated, optional)" className="input w-full" />
      <textarea name="rawText" rows={7}
        placeholder="Paste the transcript (Teams .vtt or plain text)…"
        className="input font-mono text-xs" />
      <div className="flex items-center justify-between gap-3">
        <input type="file" name="file" accept=".vtt,.txt,.text"
          className="text-xs text-neutral-500 file:mr-2 file:rounded-md file:border-0 file:bg-neutral-100 file:px-3 file:py-1.5 file:text-xs file:font-medium" />
        <button className="btn-primary" disabled={processing}>
          {processing ? <><Loader2 className="h-4 w-4 animate-spin" /> Classifying & parsing…</> : <><Sparkles className="h-4 w-4" /> Import & classify</>}
        </button>
      </div>
      {error ? <p className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">{error}</p> : null}
      {result ? <p className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-700">{result}</p> : null}
    </form>
  );
}
```

- [ ] **Step 4: Create `frontend/src/app/(app)/calendar/page.tsx`:**
```tsx
import { redirect } from "next/navigation";
import { CalendarDays } from "lucide-react";
import { getMe, api } from "@/lib/api";
import { Card, PageHeader, EmptyState, StatusBadge } from "@/components/ui";
import { MeetingImport } from "@/components/meeting-import";
import type { ApiMeeting } from "@/lib/types";

export const metadata = { title: "Calendar" };

const CLASS_LABEL: Record<string, string> = {
  standup: "Standup", one_on_one: "1:1", leadership: "Leadership",
  project: "Project", other: "Other",
};

export default async function CalendarPage() {
  const me = await getMe();
  if (!me.isManager) redirect("/");
  const meetings = await api<ApiMeeting[]>("/api/meetings");

  return (
    <>
      <PageHeader title="Calendar" subtitle="Meetings and transcripts" />
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="card-pad lg:col-span-2">
          <h3 className="section-title mb-3">Recent meetings</h3>
          {meetings.length === 0 ? (
            <EmptyState title="No meetings yet" hint="Import a transcript to get started" />
          ) : (
            <ul className="space-y-2">
              {meetings.map((m) => (
                <li key={m.id} className="flex items-center gap-3 rounded-xl border border-line px-3 py-2">
                  <CalendarDays className="h-4 w-4 shrink-0 text-brand-600" />
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-sm font-medium">{m.subject ?? "Untitled meeting"}</div>
                    <div className="text-[11px] text-neutral-400">
                      {m.ownerName}{m.startsAt ? ` · ${new Date(m.startsAt).toLocaleDateString()}` : ""}
                    </div>
                  </div>
                  {m.classification ? <StatusBadge status={CLASS_LABEL[m.classification] ?? m.classification} /> : null}
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card className="card-pad">
          <h3 className="section-title mb-3">Import a transcript</h3>
          <MeetingImport />
        </Card>
      </div>
    </>
  );
}
```

- [ ] **Step 5: Add the Calendar nav link** in `frontend/src/app/(app)/layout.tsx`. Add `CalendarDays` to the lucide import, and inside the `manager`-only nav array (next to `/assistant`):
```tsx
{ href: "/calendar", label: "Calendar", icon: <CalendarDays className="h-4 w-4" /> },
```

- [ ] **Step 6: Verify** `cd frontend && npx tsc --noEmit && npm run build` — clean.

- [ ] **Step 7: Commit** `feat(frontend): Calendar tab + meeting import`

---

### Task 9: Microsoft Graph client (mocked tests)

**Files:**
- Create: `backend/app/services/graph.py`
- Test: `backend/tests/test_graph.py`

- [ ] **Step 1: Write the failing test** (httpx mocked via a fake transport)

`backend/tests/test_graph.py`:
```python
import httpx
import pytest
from app.services import graph

def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler), base_url=graph.GRAPH)

def test_list_recent_transcripts_parses(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "calendarView" in url:
            return httpx.Response(200, json={"value": [{
                "subject": "Standup", "start": {"dateTime": "2026-06-13T09:00:00"},
                "isOnlineMeeting": True, "onlineMeeting": {"joinUrl": "https://x/join"}}]})
        if "onlineMeetings?$filter" in url:
            return httpx.Response(200, json={"value": [{"id": "meet-1"}]})
        if url.endswith("/transcripts"):
            return httpx.Response(200, json={"value": [{"id": "tr-1", "createdDateTime": "2026-06-13T10:00:00Z"}]})
        return httpx.Response(404, json={})
    monkeypatch.setattr(graph, "_http", lambda token: _client(handler))
    items = graph.list_recent_transcripts("tok", days=3)
    assert items and items[0]["subject"] == "Standup"
    assert items[0]["meetingId"] == "meet-1" and items[0]["transcriptId"] == "tr-1"

def test_fetch_transcript_text_converts_vtt(monkeypatch):
    vtt = "WEBVTT\n\n1\n00:00:01.000 --> 00:00:03.000\n<v Saket>Did the eval suite.</v>\n"
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=vtt)
    monkeypatch.setattr(graph, "_http", lambda token: _client(handler))
    text = graph.fetch_transcript_text("tok", "meet-1", "tr-1")
    assert text == "Saket: Did the eval suite."
```

- [ ] **Step 2: Implement `backend/app/services/graph.py`** (Python port of the Phase-1 `graph.ts`, using httpx + the shared `vtt_to_text`):
```python
import httpx
from urllib.parse import quote
from app.services.vtt import vtt_to_text

GRAPH = "https://graph.microsoft.com/v1.0"


def _http(token: str) -> httpx.Client:
    return httpx.Client(base_url=GRAPH, headers={"Authorization": f"Bearer {token}"},
                        timeout=30.0)


def list_recent_transcripts(token: str, days: int = 3) -> list[dict]:
    from datetime import datetime, timedelta, timezone
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=days)
    out: list[dict] = []
    with _http(token) as c:
        ev = c.get("/me/calendarView", params={
            "startDateTime": start.isoformat(), "endDateTime": end.isoformat(),
            "$select": "subject,start,isOnlineMeeting,onlineMeeting",
            "$orderby": "start/dateTime desc", "$top": 25})
        ev.raise_for_status()
        for e in ev.json().get("value", []):
            join = (e.get("onlineMeeting") or {}).get("joinUrl")
            if not e.get("isOnlineMeeting") or not join:
                continue
            try:
                mr = c.get("/me/onlineMeetings",
                           params={"$filter": f"JoinWebUrl eq '{join}'"})
                mr.raise_for_status()
                meeting = (mr.json().get("value") or [None])[0]
                if not meeting:
                    continue
                tr = c.get(f"/me/onlineMeetings/{meeting['id']}/transcripts")
                tr.raise_for_status()
                for t in tr.json().get("value", []):
                    out.append({"subject": e.get("subject") or "Teams meeting",
                                "start": e["start"]["dateTime"], "meetingId": meeting["id"],
                                "transcriptId": t["id"], "createdDateTime": t.get("createdDateTime")})
            except httpx.HTTPError:
                continue
    return out


def fetch_transcript_text(token: str, meeting_id: str, transcript_id: str) -> str:
    with _http(token) as c:
        r = c.get(f"/me/onlineMeetings/{meeting_id}/transcripts/{transcript_id}/content",
                  params={"$format": "text/vtt"})
        r.raise_for_status()
        return vtt_to_text(r.text)


def exchange_code(token_endpoint: str, client_id: str, client_secret: str,
                  code: str, redirect_uri: str) -> dict:
    with httpx.Client(timeout=30.0) as c:
        r = c.post(token_endpoint, data={
            "client_id": client_id, "client_secret": client_secret,
            "grant_type": "authorization_code", "code": code,
            "redirect_uri": redirect_uri,
            "scope": "openid profile email offline_access User.Read Calendars.Read "
                     "OnlineMeetings.Read OnlineMeetingTranscript.Read.All"})
        r.raise_for_status()
        return r.json()


def refresh_token(token_endpoint: str, client_id: str, client_secret: str,
                  refresh: str) -> dict:
    with httpx.Client(timeout=30.0) as c:
        r = c.post(token_endpoint, data={
            "client_id": client_id, "client_secret": client_secret,
            "grant_type": "refresh_token", "refresh_token": refresh})
        r.raise_for_status()
        return r.json()
```

- [ ] **Step 3: Run — pass.** `.venv/bin/pytest tests/test_graph.py -v` then full `-m "not bedrock"`.

- [ ] **Step 4: Commit** `feat(backend): Microsoft Graph client (calendar + transcripts)`

---

### Task 10: Integrations API + Microsoft OAuth (env-gated)

**Files:**
- Create: `backend/app/api/integrations.py`
- Modify: `backend/app/main.py` (register)
- Test: `backend/tests/test_integrations.py`

- [ ] **Step 1: Write the failing test:**

`backend/tests/test_integrations.py`:
```python
from tests.conftest import login

def test_integrations_list_empty(client, org):
    login(client, "saket")
    assert client.get("/api/integrations").json() == []

def test_connect_disabled_when_not_configured(client, org):
    login(client, "siddhant")
    res = client.get("/api/integrations/microsoft/connect", follow_redirects=False)
    # not configured → 400 with a clear message (no env vars in tests)
    assert res.status_code == 400
    assert "not configured" in res.json()["detail"].lower()

def test_integration_row_hides_tokens(client, org, db):
    from app.db.models import Integration
    from app.core.crypto import encrypt
    db.add(Integration(user_id=org["siddhant"].id, provider="microsoft",
                       access_token_enc=encrypt("secret-token"),
                       refresh_token_enc=encrypt("refresh"), status="connected"))
    db.flush()
    login(client, "siddhant")
    rows = client.get("/api/integrations").json()
    assert rows and rows[0]["provider"] == "microsoft" and rows[0]["status"] == "connected"
    blob = str(rows)
    assert "secret-token" not in blob and "access_token_enc" not in blob

def test_disconnect(client, org, db):
    from app.db.models import Integration
    db.add(Integration(user_id=org["siddhant"].id, provider="microsoft", status="connected"))
    db.flush()
    login(client, "siddhant")
    assert client.delete("/api/integrations/microsoft").status_code == 200
    assert client.get("/api/integrations").json() == []
```

- [ ] **Step 2: Implement `backend/app/api/integrations.py`:**
```python
import hashlib
import hmac
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.crypto import encrypt
from app.core.deps import get_current_user, get_db
from app.db.models import Integration, User, utcnow
from app.services.audit import log_audit
from app.services.graph import exchange_code

router = APIRouter(prefix="/api/integrations", tags=["integrations"])

SCOPES = ("openid profile email offline_access User.Read Calendars.Read "
          "OnlineMeetings.Read OnlineMeetingTranscript.Read.All")


def _token_endpoint() -> str:
    issuer = get_settings().AUTH_MICROSOFT_ENTRA_ID_ISSUER
    return issuer.replace("/v2.0", "").rstrip("/") + "/oauth2/v2.0/token"


def _authorize_endpoint() -> str:
    issuer = get_settings().AUTH_MICROSOFT_ENTRA_ID_ISSUER
    return issuer.replace("/v2.0", "").rstrip("/") + "/oauth2/v2.0/authorize"


def _redirect_uri() -> str:
    return get_settings().PUBLIC_BASE_URL.rstrip("/") + "/api/integrations/microsoft/callback"


def _state_for(user_id: str) -> str:
    sig = hmac.new(get_settings().AUTH_SECRET.encode(), user_id.encode(),
                   hashlib.sha256).hexdigest()[:16]
    return f"{user_id}.{sig}"


def _verify_state(state: str) -> str | None:
    try:
        uid, sig = state.rsplit(".", 1)
    except ValueError:
        return None
    return uid if hmac.compare_digest(_state_for(uid).split(".")[1], sig) else None


@router.get("")
def list_integrations(db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    rows = db.execute(select(Integration).where(Integration.user_id == me.id)).scalars().all()
    return [{"provider": r.provider, "status": r.status,
             "expiresAt": r.expires_at.isoformat() if r.expires_at else None,
             "connectedAt": r.created_at.isoformat()} for r in rows]


@router.get("/microsoft/connect")
def connect(db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    s = get_settings()
    if not s.microsoft_enabled:
        raise HTTPException(400, "Microsoft 365 connect is not configured. Ask your admin "
                                 "to set the AUTH_MICROSOFT_ENTRA_ID_* environment variables.")
    from urllib.parse import urlencode
    params = urlencode({"client_id": s.AUTH_MICROSOFT_ENTRA_ID_ID, "response_type": "code",
                        "redirect_uri": _redirect_uri(), "response_mode": "query",
                        "scope": SCOPES, "state": _state_for(str(me.id))})
    return RedirectResponse(f"{_authorize_endpoint()}?{params}")


@router.get("/microsoft/callback")
def callback(code: str = Query(...), state: str = Query(...),
             db: Session = Depends(get_db)):
    s = get_settings()
    uid = _verify_state(state)
    if not uid:
        raise HTTPException(400, "Invalid OAuth state")
    user = db.get(User, uid)
    if not user:
        raise HTTPException(400, "Unknown user")
    tok = exchange_code(_token_endpoint(), s.AUTH_MICROSOFT_ENTRA_ID_ID,
                        s.AUTH_MICROSOFT_ENTRA_ID_SECRET, code, _redirect_uri())
    from datetime import timedelta
    expires = utcnow() + timedelta(seconds=int(tok.get("expires_in", 3600)))
    stmt = pg_insert(Integration).values(
        user_id=user.id, provider="microsoft",
        access_token_enc=encrypt(tok["access_token"]),
        refresh_token_enc=encrypt(tok.get("refresh_token")),
        scopes=SCOPES, status="connected", expires_at=expires, updated_at=utcnow(),
    ).on_conflict_do_update(
        constraint="integration_user_provider_idx",
        set_={"access_token_enc": encrypt(tok["access_token"]),
              "refresh_token_enc": encrypt(tok.get("refresh_token")),
              "status": "connected", "expires_at": expires, "updated_at": utcnow()})
    db.execute(stmt); db.commit()
    log_audit(db, actor=user, action="integration.connect", entity="integration",
              entity_id="microsoft")
    return RedirectResponse(s.PUBLIC_BASE_URL.rstrip("/") + "/integrations?connected=1")


@router.delete("/microsoft")
def disconnect(db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    db.query(Integration).filter(Integration.user_id == me.id,
                                 Integration.provider == "microsoft").delete()
    db.commit()
    log_audit(db, actor=me, action="integration.disconnect", entity="integration",
              entity_id="microsoft")
    return {"ok": True}
```
Register in `main.py`.

- [ ] **Step 3: Run — pass.** Full suite `-m "not bedrock"`.

- [ ] **Step 4: Commit** `feat(backend): integrations API + Microsoft OAuth (env-gated, encrypted tokens)`

---

### Task 11: Sync endpoint + scheduler (manual trigger + background)

**Files:**
- Create: `backend/app/services/sync.py`, `backend/app/scheduler/__init__.py`, `backend/app/scheduler/jobs.py`
- Modify: `backend/app/api/integrations.py` (add `POST /microsoft/sync`), `backend/app/main.py` (start scheduler on startup)
- Test: `backend/tests/test_sync.py`

- [ ] **Step 1: Implement the sync service** `backend/app/services/sync.py`:
```python
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.crypto import decrypt, encrypt
from app.db.models import Integration, Meeting, User, utcnow
from app.services import graph
from app.services.ingest import ingest_transcript


def _valid_token(db: Session, integ: Integration) -> str | None:
    """Return a usable access token, refreshing if expired."""
    s = get_settings()
    if integ.expires_at and integ.expires_at > utcnow():
        return decrypt(integ.access_token_enc)
    refresh = decrypt(integ.refresh_token_enc)
    if not refresh:
        return decrypt(integ.access_token_enc)
    endpoint = s.AUTH_MICROSOFT_ENTRA_ID_ISSUER.replace("/v2.0", "").rstrip("/") + "/oauth2/v2.0/token"
    try:
        tok = graph.refresh_token(endpoint, s.AUTH_MICROSOFT_ENTRA_ID_ID,
                                  s.AUTH_MICROSOFT_ENTRA_ID_SECRET, refresh)
    except Exception:
        integ.status = "error"
        return None
    from datetime import timedelta
    integ.access_token_enc = encrypt(tok["access_token"])
    if tok.get("refresh_token"):
        integ.refresh_token_enc = encrypt(tok["refresh_token"])
    integ.expires_at = utcnow() + timedelta(seconds=int(tok.get("expires_in", 3600)))
    return tok["access_token"]


def sync_user(db: Session, user: User, days: int = 3) -> dict:
    """Fetch the user's recent transcribed meetings and ingest any not seen before."""
    integ = db.execute(select(Integration).where(
        Integration.user_id == user.id, Integration.provider == "microsoft")
    ).scalar_one_or_none()
    if not integ:
        return {"ingested": 0, "error": "not connected"}
    token = _valid_token(db, integ)
    if not token:
        return {"ingested": 0, "error": "token refresh failed"}
    items = graph.list_recent_transcripts(token, days=days)
    ingested = 0
    for it in items:
        seen = db.execute(select(Meeting.id).where(
            Meeting.owner_id == user.id, Meeting.graph_event_id == it["meetingId"])
        ).first()
        if seen:
            continue
        raw = graph.fetch_transcript_text(token, it["meetingId"], it["transcriptId"])
        if not raw.strip():
            continue
        starts = datetime.fromisoformat(it["start"].replace("Z", "+00:00")).replace(tzinfo=None)
        ingest_transcript(db, owner=user, raw_text=raw, subject=it["subject"],
                          meeting_date=starts.date(), source="graph",
                          graph_event_id=it["meetingId"], starts_at=starts)
        ingested += 1
    db.commit()
    return {"ingested": ingested}
```

- [ ] **Step 2: Add the manual sync endpoint** to `backend/app/api/integrations.py`:
```python
@router.post("/microsoft/sync")
def sync_now(db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    from app.core.rbac import is_manager
    if not is_manager(db, me):
        raise HTTPException(403, "Manager access required")
    from app.services.sync import sync_user
    return sync_user(db, me)
```

- [ ] **Step 3: Scheduler** `backend/app/scheduler/jobs.py`:
```python
from app.core.config import get_settings
from app.db.base import SessionLocal
from sqlalchemy import select


def sync_all_connected() -> None:
    """Periodic: sync every user with a connected Microsoft integration."""
    if not get_settings().microsoft_enabled:
        return
    from app.db.models import Integration, User
    from app.services.sync import sync_user
    db = SessionLocal()
    try:
        users = db.execute(
            select(User).join(Integration, Integration.user_id == User.id)
            .where(Integration.provider == "microsoft", Integration.status == "connected")
        ).scalars().all()
        for u in users:
            try:
                sync_user(db, u)
            except Exception:
                db.rollback()
    finally:
        db.close()
```
`backend/app/scheduler/__init__.py`:
```python
from apscheduler.schedulers.background import BackgroundScheduler
from app.core.config import get_settings
from app.scheduler.jobs import sync_all_connected

_scheduler: BackgroundScheduler | None = None


def start_scheduler() -> None:
    global _scheduler
    if _scheduler or not get_settings().microsoft_enabled:
        return  # no-op when Microsoft isn't configured (incl. tests)
    _scheduler = BackgroundScheduler(daemon=True)
    _scheduler.add_job(sync_all_connected, "interval", minutes=30, id="ms-sync")
    _scheduler.start()
```
Wire startup in `backend/app/main.py` (after the routers):
```python
from app.scheduler import start_scheduler

@app.on_event("startup")
def _startup():
    start_scheduler()
```

- [ ] **Step 4: Write the failing test** (Graph + ingest monkeypatched; no real Microsoft/AWS)

`backend/tests/test_sync.py`:
```python
import pytest
from datetime import date
from tests.conftest import login

@pytest.fixture
def connected(client, org, db):
    from app.db.models import Integration
    from app.core.crypto import encrypt
    from datetime import timedelta
    from app.db.models import utcnow
    db.add(Integration(user_id=org["siddhant"].id, provider="microsoft",
                       access_token_enc=encrypt("tok"), refresh_token_enc=encrypt("ref"),
                       status="connected", expires_at=utcnow() + timedelta(hours=1)))
    db.flush()
    return org

def test_sync_ingests_new_meetings(client, connected, db, monkeypatch):
    monkeypatch.setattr("app.services.sync.graph.list_recent_transcripts",
                        lambda token, days=3: [{
                            "subject": "Standup", "start": "2026-06-13T09:00:00",
                            "meetingId": "m1", "transcriptId": "t1"}])
    monkeypatch.setattr("app.services.sync.graph.fetch_transcript_text",
                        lambda token, m, t: "Saket: did the eval suite today.")
    monkeypatch.setattr("app.services.sync.ingest_transcript",
                        lambda db, **kw: {"meetingId": "x", "proposalCount": 1, "chunkCount": 1})
    login(client, "siddhant")
    res = client.post("/api/integrations/microsoft/sync").json()
    assert res["ingested"] == 1

def test_sync_skips_already_seen(client, connected, db, monkeypatch):
    from app.db.models import Meeting
    db.add(Meeting(owner_id=connected["siddhant"].id, graph_event_id="m1", subject="Standup"))
    db.flush()
    monkeypatch.setattr("app.services.sync.graph.list_recent_transcripts",
                        lambda token, days=3: [{"subject": "Standup",
                            "start": "2026-06-13T09:00:00", "meetingId": "m1", "transcriptId": "t1"}])
    called = {"n": 0}
    def fake_fetch(*a, **k):
        called["n"] += 1; return "x"
    monkeypatch.setattr("app.services.sync.graph.fetch_transcript_text", fake_fetch)
    login(client, "siddhant")
    res = client.post("/api/integrations/microsoft/sync").json()
    assert res["ingested"] == 0 and called["n"] == 0  # skipped, never fetched

def test_sync_requires_connection(client, org):
    login(client, "siddhant")  # no integration row
    res = client.post("/api/integrations/microsoft/sync").json()
    assert res["ingested"] == 0 and "not connected" in res["error"]

def test_member_cannot_sync(client, org):
    login(client, "saket")
    assert client.post("/api/integrations/microsoft/sync").status_code == 403
```
Note: FastAPI's deprecated `@app.on_event("startup")` is fine for this scale; if the installed FastAPI warns, switch to a lifespan handler — but the scheduler is a no-op in tests (Microsoft disabled) so startup does nothing there.

- [ ] **Step 5: Run — pass.** Full suite `-m "not bedrock"`.

- [ ] **Step 6: Commit** `feat(backend): Graph sync service + APScheduler job + manual sync endpoint`

---

### Task 12: Integrations tab (frontend)

**Files:**
- Create: `frontend/src/app/(app)/integrations/page.tsx`, `frontend/src/components/integration-panel.tsx`
- Modify: `frontend/src/app/(app)/layout.tsx` (add Integrations nav), `frontend/src/lib/types.ts` (add `ApiIntegration`)

- [ ] **Step 1: Add the type** to `frontend/src/lib/types.ts`:
```ts
export type ApiIntegration = {
  provider: string; status: string; expiresAt: string | null; connectedAt: string;
};
```

- [ ] **Step 2: Create `frontend/src/components/integration-panel.tsx`** (client — connect/disconnect/sync buttons):
```tsx
"use client";
import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { Loader2, Plug, RefreshCw, Unplug } from "lucide-react";
import type { ApiIntegration } from "@/lib/types";

export function IntegrationPanel({ microsoft }: { microsoft: ApiIntegration | null }) {
  const router = useRouter();
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, start] = useTransition();

  async function call(path: string, method: string) {
    const res = await fetch(path, { method });
    if (!res.ok) { setMsg((await res.json().catch(() => ({}))).detail ?? "Failed"); return; }
    router.refresh();
  }

  if (!microsoft) {
    return (
      <button className="btn-primary" onClick={() => { window.location.href = "/api/integrations/microsoft/connect"; }}>
        <Plug className="h-4 w-4" /> Connect Microsoft 365
      </button>
    );
  }
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2 text-sm">
        <span className="badge border border-emerald-200 bg-emerald-50 text-emerald-700">{microsoft.status}</span>
        <span className="text-neutral-400 text-xs">since {new Date(microsoft.connectedAt).toLocaleDateString()}</span>
      </div>
      <div className="flex gap-2">
        <button className="btn-ghost" disabled={busy}
          onClick={() => start(async () => { setMsg(null); const r = await fetch("/api/integrations/microsoft/sync", { method: "POST" }); const j = await r.json(); setMsg(r.ok ? `Synced — ${j.ingested ?? 0} new meeting(s).` : (j.detail ?? "Sync failed")); router.refresh(); })}>
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />} Sync now
        </button>
        <button className="btn-ghost text-rose-600" onClick={() => call("/api/integrations/microsoft", "DELETE")}>
          <Unplug className="h-4 w-4" /> Disconnect
        </button>
      </div>
      {msg ? <p className="text-xs text-neutral-500">{msg}</p> : null}
    </div>
  );
}
```

- [ ] **Step 3: Create `frontend/src/app/(app)/integrations/page.tsx`:**
```tsx
import { getMe, api } from "@/lib/api";
import { Card, PageHeader } from "@/components/ui";
import { IntegrationPanel } from "@/components/integration-panel";
import type { ApiIntegration } from "@/lib/types";

export const metadata = { title: "Integrations" };

export default async function IntegrationsPage() {
  await getMe();
  const rows = await api<ApiIntegration[]>("/api/integrations");
  const microsoft = rows.find((r) => r.provider === "microsoft") ?? null;

  return (
    <>
      <PageHeader title="Integrations" subtitle="Connect your tools so Pulse can read your meetings" />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="card-pad">
          <div className="mb-2 flex items-center gap-2">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-neutral-100">
              <svg viewBox="0 0 21 21" className="h-5 w-5" aria-hidden>
                <rect x="1" y="1" width="9" height="9" fill="#f25022" />
                <rect x="11" y="1" width="9" height="9" fill="#7fba00" />
                <rect x="1" y="11" width="9" height="9" fill="#00a4ef" />
                <rect x="11" y="11" width="9" height="9" fill="#ffb900" />
              </svg>
            </span>
            <div>
              <div className="text-sm font-medium">Microsoft 365</div>
              <div className="text-[11px] text-neutral-400">Teams meeting transcripts, calendar</div>
            </div>
          </div>
          <p className="mb-3 text-xs leading-relaxed text-neutral-500">
            Connecting lets Pulse fetch transcripts for meetings you attend (transcription must be ON).
            SharePoint and email connectors are coming next.
          </p>
          <IntegrationPanel microsoft={microsoft} />
        </Card>
      </div>
    </>
  );
}
```

- [ ] **Step 4: Add the Integrations nav link** in `frontend/src/app/(app)/layout.tsx` — `Plug` to the lucide import, and to the base nav (visible to everyone — connecting is per-user):
```tsx
{ href: "/integrations", label: "Integrations", icon: <Plug className="h-4 w-4" /> },
```

- [ ] **Step 5: Verify** `cd frontend && npx tsc --noEmit && npm run build` — clean.

- [ ] **Step 6: Commit** `feat(frontend): Integrations tab (Microsoft connect/sync/disconnect)`

---

### Task 13: Extend the Saket privacy suite for Phase 2

**Files:**
- Modify: `backend/tests/test_privacy_saket.py`

- [ ] **Step 1: Append Phase 2 assertions** to `backend/tests/test_privacy_saket.py`:
```python
def test_saket_cannot_see_managers_meetings(client, seeded, db):
    from app.db.models import Meeting
    from datetime import date
    db.add(Meeting(owner_id=seeded["siddhant"].id, subject="Leadership sync",
                   classification="leadership"))
    db.flush()
    login(client, "saket")
    assert client.get("/api/meetings").json() == []

def test_saket_cannot_open_managers_meeting(client, seeded, db):
    from app.db.models import Meeting
    m = Meeting(owner_id=seeded["siddhant"].id, subject="Leadership sync")
    db.add(m); db.flush()
    login(client, "saket")
    assert client.get(f"/api/meetings/{m.id}").status_code == 404

def test_saket_cannot_import_meetings(client, seeded):
    login(client, "saket")
    res = client.post("/api/meetings/import",
                      data={"rawText": "x", "subject": "S", "meetingDate": "2026-06-13"},
                      files={"file": ("e.txt", b"")})
    assert res.status_code == 403

def test_saket_search_excludes_manager_transcripts(client, seeded, db, monkeypatch):
    from app.db.models import Transcript
    from datetime import date
    monkeypatch.setattr("app.services.chunks.embed_batch", lambda texts: [[0.2] * 1024 for _ in texts])
    monkeypatch.setattr("app.services.chunks.embed_text", lambda t: [0.2] * 1024)
    from app.services.chunks import embed_transcript
    t = Transcript(uploader_id=seeded["siddhant"].id, meeting_date=date(2026, 6, 13),
                   raw_text="Confidential leadership notes about restructuring.",
                   meeting_subject="Leadership")
    db.add(t); db.flush(); embed_transcript(db, t); db.flush()
    login(client, "saket")
    assert client.get("/api/search?q=restructuring").json() == []

def test_saket_integration_tokens_are_his_own_only(client, seeded, db):
    from app.db.models import Integration
    from app.core.crypto import encrypt
    db.add(Integration(user_id=seeded["siddhant"].id, provider="microsoft",
                       access_token_enc=encrypt("siddhant-secret"), status="connected"))
    db.flush()
    login(client, "saket")
    # saket's integration list shows only HIS rows (none) — never siddhant's token
    rows = client.get("/api/integrations").json()
    assert rows == []
    assert "siddhant-secret" not in str(rows)
```

- [ ] **Step 2: Run the suite** `.venv/bin/pytest tests/test_privacy_saket.py -v` — all pass. Then the whole suite `-m "not bedrock"`. If any FAIL, the responsible router has a scoping bug — STOP and report (do not weaken the test).

- [ ] **Step 3: Commit** `test(backend): extend Saket privacy suite for meeting layer`

---

### Task 14: Live AI integration test + Docker e2e + docs

**Files:**
- Modify: root `README.md`
- Create: `backend/tests/test_phase2_live.py`

- [ ] **Step 1: Live end-to-end AI test** (gated, real Bedrock — proves classify+route+embed+search cohere). `backend/tests/test_phase2_live.py`:
```python
import os
import pytest
from datetime import date

needs_aws = pytest.mark.skipif(
    not (os.environ.get("AWS_ACCESS_KEY_ID") or os.environ.get("AWS_PROFILE")),
    reason="no AWS credentials in env")

STANDUP = ("Siddhant: Morning standup. Saket?\n"
           "Saket: Yesterday I finished the model evaluation suite, all baselines done. "
           "Today I start the fine-tuning scripts. No blockers.\n"
           "Shivam: CI/CD pipeline migration is fully done. Today cloud architecture, "
           "but I'm blocked on the networking team for VPC peering approval.")

@needs_aws
@pytest.mark.bedrock
def test_live_ingest_classifies_extracts_embeds_and_searches(db, org):
    from app.services.ingest import ingest_transcript
    from app.services.chunks import search_chunks
    from app.db.models import Transcript
    from sqlalchemy import select
    res = ingest_transcript(db, owner=org["siddhant"], raw_text=STANDUP,
                            subject="Morning Standup", meeting_date=date(2026, 6, 13))
    db.flush()
    assert res["classification"] == "standup"
    assert res["proposalCount"] >= 2
    assert res["chunkCount"] >= 1
    tids = list(db.execute(select(Transcript.id).where(
        Transcript.uploader_id == org["siddhant"].id)).scalars())
    hits = search_chunks(db, "what is blocking the networking work?", tids)
    assert hits and "vpc" in hits[0]["text"].lower()
```
Run with creds: `cd backend && AWS_PROFILE=default AWS_REGION=ap-southeast-1 .venv/bin/pytest tests/test_phase2_live.py -m bedrock -v` → passes (uses Claude in ap-southeast-1 for classify/extract and Titan in ap-south-1 for embed; the DB is the :5433 test container which has pgvector).

- [ ] **Step 2: Docker e2e against the test stack** (real AI requires AWS creds in the container — pass them through). Update `docker-compose.test.yml` to forward AWS env for the live check, then:
```bash
cd "/Users/siddhant/Claude/Projects/Team management/pulse"
# export AWS creds to env so compose can pass them in (SSO: aws configure export-credentials --format env-no-export)
docker compose -f docker-compose.yml -f docker-compose.test.yml --profile test up -d --build
curl -s http://localhost:8000/api/health
docker compose -f docker-compose.yml -f docker-compose.test.yml --profile test exec -T backend python -m app.db.seed
# login + import a standup transcript through the proxy, approve, confirm a calendar meeting + search
```
If AWS creds aren't easily injectable into the container, run the live AI portion against the host backend (uvicorn on the test DB with `AWS_PROFILE=default`) and keep the Docker check to the non-AI pages (login, calendar list renders, integrations tab renders, all 200). Document whichever path you used.

- [ ] **Step 3: Update `README.md`** — add a "Phase 2 — Meeting layer" subsection covering: the new Calendar and Integrations tabs; that classification + extraction + embeddings + search work via manual paste with no Microsoft needed; embeddings use Titan v2 in `BEDROCK_EMBED_REGION` (ap-south-1, separate from the Claude region) — note `botocore[crt]` is required for SSO login creds; Microsoft connect is optional and env-gated (`AUTH_MICROSOFT_ENTRA_ID_*` + `PUBLIC_BASE_URL`), with per-user OAuth, encrypted tokens, and a 30-min background sync; the new migration revision id (from Task 1) and that Neon needs `alembic upgrade head` to apply it. Keep the Phase-2 fast-follows note.

- [ ] **Step 4: Final verification matrix:**
```bash
cd backend && .venv/bin/pytest -q -m "not bedrock"     # all green (≈ 89 + new)
AWS_PROFILE=default .venv/bin/pytest -q -m bedrock      # live AI green (classify, embed, ingest, project)
cd ../frontend && npx tsc --noEmit && npm run build      # clean
```

- [ ] **Step 5: Commit** `test: phase-2 live AI e2e + docs`

---

## Self-review notes (addressed inline)

- **Spec coverage:** integrations/meetings/transcriptChunks tables (T1) ✓; Microsoft OAuth env-gated + encrypted tokens (T2,T10) ✓; Graph client (T9); Calendar tab manual+synced (T8); classification + type-routed extraction + new-project proposals (T5,T6,T7); pgvector embeddings + RBAC search (T3,T4); sync scheduler (T11); Integrations tab (T12); Saket suite extension (T13). Exit criteria (connected user's meetings appear/classify/produce proposals; corpus searchable) proven by T11 (sync→meetings), T7 (classify→proposals), T4+T14 (search). ✓
- **Embeddings region** is a real constraint discovered before planning (Titan absent in ap-southeast-1) — handled with a dedicated setting, not an afterthought.
- **No Microsoft dependency for the core deliverable:** every AI path is exercised through manual paste; OAuth/Graph/sync are env-gated and mock-tested, so the plan is fully runnable today and lights up real Teams fetch the moment Entra vars are filled.
- **Type consistency:** `ingest_transcript` signature is identical in its definition (T7), the sync caller (T11), and the live test (T14); `Classification`/`StandupExtraction`/`DetectedProject` names match across agent modules and their monkeypatch targets.

## Out of scope (later phases)

Phase 3: manager copilot chat over this search corpus, private notes. Phase 4: hierarchical rollups + role-aware briefs (the meeting classifications and chunks built here are their inputs). Phase 5: derived utilization. Also deferred: SharePoint/email connectors (the Integrations panel has the slot), org-wide application-permission Graph access, and subtree-scoping the three Phase-1 fast-follows (dashboard/audit/transcript-list).
