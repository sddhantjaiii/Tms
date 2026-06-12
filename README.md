# Pulse — Team Management for Klypup

A two-service monorepo that replaces the IT Team Performance Tracker spreadsheet.

- **frontend/** — Next.js 15 (App Router, server actions, custom cookie session). The UI.
- **backend/** — FastAPI + SQLAlchemy + Alembic + Strands Agents. Owns the database, auth, AI, and every API endpoint.

Sign-in is email + password, admin-managed. Microsoft 365 sign-in and Teams transcript auto-fetch return as Integrations in Phase 2.

---

## What it does

**Role-based visibility through the org chart.** Every person has a manager. You see yourself plus everyone in your reporting subtree, recursively — a lead sees their reports, the CTO sees every lead and their teams. Admins see and manage everything. There are no hardcoded "CEO/CTO" roles — visibility is purely the manager chain, editable in Admin.

**Monthly Performance Tracker.** The live version of the Excel: per-member project, allocation, status, tasks planned vs completed, performance score, remarks. Auto-computed completion rates and totals, month navigation, one-click "start from last month", and `.xlsx` export in the original sheet's format.

**Tasks & deliverables.** Per-member task lists per month (the per-employee Excel tabs): status, % complete, dates, weekly updates, blockers, and manager comments.

**Daily standups.** Morning and evening entries per person per day (done / next / blockers), with a who's-posted dashboard view.

**AI Assistant (standup automation).** Import a Teams meeting transcript — paste/upload (.vtt/.txt). Claude (via AWS Bedrock, Strands Agents) extracts per-person standup entries, task progress updates, and newly-mentioned tasks. Everything lands as **pending proposals** — a manager approves or rejects each one. Only approved items touch real data, and every applied change is tagged `AI` in the activity log.

**Admin & audit.** Manage people, emails, manager chain (cycle-proof), projects, admin/active flags. Full activity log.

---

## Stack

| Layer | Tech |
|-------|------|
| Frontend | Next.js 15, React 19, Tailwind CSS, Recharts |
| Backend | FastAPI, SQLAlchemy 2, Alembic, psycopg3 |
| AI | Strands Agents + AWS Bedrock (Claude) |
| Database | PostgreSQL + pgvector (Neon in prod; pgvector/pgvector:pg16 for local e2e) |
| Auth | Custom cookie session (pulse\_session); bcrypt passwords |

---

## Setup

### Backend

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env             # then edit .env with your values
```

**Database migrations:**

_Existing Neon DB_ (tables already created by Drizzle — production):
```bash
.venv/bin/alembic stamp d783a27e5e40   # mark baseline as already applied
.venv/bin/alembic upgrade head          # applies only the pgvector extension
```

_Fresh DB_ (tests, Docker, staging):
```bash
.venv/bin/alembic upgrade head          # creates all tables + pgvector
```

**Seed data:**
```bash
python -m app.db.seed
```

**Run:**
```bash
uvicorn app.main:app --port 8000 --reload
```

### Frontend

```bash
cd frontend
npm install
```

Create `frontend/.env.local`:
```
BACKEND_URL=http://localhost:8000
```

**Run:**
```bash
npm run dev     # http://localhost:3000
```

---

## AWS / Bedrock auth

Authentication is **IAM only** — the backend uses the standard boto3 credential chain. There is no bearer token / API key mode.

Pick one method:

| Method | How |
|--------|-----|
| AWS CLI profile | `aws configure` or `aws sso login` |
| Environment variables | `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN` |
| EC2 / ECS / Lambda | Instance / task role — no config needed |

Set `AWS_REGION` and `BEDROCK_MODEL_ID` in `backend/.env`. Enable the model in **Bedrock → Model access** first.

---

## Docker

**Default stack** (backend + frontend, backend points at your Neon DB):
```bash
docker compose up --build
```
Requires `backend/.env` with `DATABASE_URL` pointing at Neon.

**Local e2e test stack** (throwaway pgvector container on port 5433):
```bash
docker compose -f docker-compose.yml -f docker-compose.test.yml --profile test up -d --build
# seed the test DB:
docker compose -f docker-compose.yml -f docker-compose.test.yml --profile test exec backend python -m app.db.seed
```

---

## Tests

**Backend (85 tests, includes Saket privacy suite):**
```bash
cd backend
.venv/bin/pytest -q -m "not bedrock"
```

**Live AI smoke tests** (requires AWS credentials with Bedrock access):
```bash
cd backend
.venv/bin/pytest -m bedrock
```

**Frontend Playwright e2e** (requires the e2e test stack to be running — see Docker above):
```bash
cd frontend
npx playwright test
```

---

## RBAC setup

Set it up in **Admin → Users → Reports to**: CEO has no manager; CTO reports to CEO; AI Lead reports to CTO; AI team reports to AI Lead. Then CEO sees all, CTO sees AI Lead + AI team, AI Lead sees their team, members see only themselves. The seed makes `siddhant.jaiswal@klypup.com` top-of-chain and admin.

---

## Phase 2 note

Microsoft 365 sign-in and Teams transcript auto-fetch are scoped to Phase 2. When enabled, they will appear as Integrations in the UI — no env vars need to be set for Phase 1.

## Known fast-follows (tracked for Phase 2)

Three behaviors were ported 1:1 from the original app and are intentionally unchanged in Phase 1, but conflict with the spec's "scope every list by subtree" rule once more sensitive data lands:

- Dashboard `recentAudit` is org-wide for every user (metadata only — actor + action name).
- `GET /api/audit` is manager-gated but not subtree-scoped, and rows include `detail` payloads.
- `GET /api/assistant/transcripts` shows all managers all transcript subjects/summaries.

All three get scoped when Phase 2's meeting classification and Phase 3's private notes arrive.
