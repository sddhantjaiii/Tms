# Pulse — Team Management for Klypup

A two-service monorepo that replaces the IT Team Performance Tracker spreadsheet.

- **frontend/** — Next.js 15 (App Router, server actions, custom cookie session). The UI.
- **backend/** — FastAPI + SQLAlchemy + Alembic + Strands Agents. Owns the database, auth, AI, and every API endpoint.

Sign-in is email + password, admin-managed. Connecting a Microsoft 365 account (per user, in the Integrations tab) lets Pulse auto-fetch your Teams meeting transcripts.

---

## What it does

**Role-based visibility through the org chart.** Every person has a manager. You see yourself plus everyone in your reporting subtree, recursively — a lead sees their reports, the CTO sees every lead and their teams. Admins see and manage everything. There are no hardcoded "CEO/CTO" roles — visibility is purely the manager chain, editable in Admin.

**Monthly Performance Tracker.** The live version of the Excel: per-member project, allocation, status, tasks planned vs completed, performance score, remarks. Auto-computed completion rates and totals, month navigation, one-click "start from last month", and `.xlsx` export in the original sheet's format.

**Tasks & deliverables.** Per-member task lists per month (the per-employee Excel tabs): status, % complete, dates, weekly updates, blockers, and manager comments.

**Daily standups.** Morning and evening entries per person per day (done / next / blockers), with a who's-posted dashboard view.

**AI Assistant (standup automation).** Import a Teams meeting transcript — paste/upload (.vtt/.txt). Claude (via AWS Bedrock, Strands Agents) extracts per-person standup entries, task progress updates, and newly-mentioned tasks. Everything lands as **pending proposals** — a manager approves or rejects each one. Only approved items touch real data, and every applied change is tagged `AI` in the activity log.

**Calendar & meeting layer (Phase 2).** Every transcribed meeting — pasted on the Calendar tab, or auto-fetched from a connected Microsoft account — becomes a meeting that the AI **classifies** (`standup | 1:1 | leadership | project | other`) and routes to the matching extractor: standups produce the standup/task proposals above; project discussions produce **new-project proposals**. Each transcript is chunked and embedded into pgvector, so the whole corpus is **semantically searchable** (`/api/search`), RBAC-scoped to what you're allowed to see.

**Integrations (Phase 2).** Connect Microsoft 365 per user (OAuth, tokens encrypted at rest). A background job (every 30 min) and a manual "Sync now" button pull your recent transcribed meetings through the same classify→route→embed pipeline. Env-gated: with no Entra config the tab shows setup guidance and everything else still works via manual paste.

**Copilot & private notes (Phase 3).** A chat **Copilot** — a Strands agent whose RBAC-scoped tools record private notes, summarize team status (reviews/tasks/blockers), search the transcript corpus with citations, and add 1:1 talking points. Every tool re-enforces the org chart, so it can't reach outside the caller's subtree; each turn shows which tools fired as chips. **Private notes** are an author-only journal on the people you manage, with a per-note "share with my direct manager" toggle — the subject can never see a note about themselves, note bodies never enter the audit log or any AI prompt, and the notes resurface beside the monthly review you're writing.

**Smart dashboard, rollups & utilization (Phase 5).** The dashboard opens with a **role-aware AI brief** (replaces the time-of-day greeting) — what changed, what's blocked, who to talk to, metric deltas, top-3 — scoped to your subtree (Priti org-wide, you your team, Saket his own day), generated morning/evening and refreshable, every line linking its source. **Hierarchical rollups**: the group standup auto-drafts your team's day for the Satish 1:1, you approve it, and it flows up into Priti's brief; blockers become 1:1 talking points. **Derived utilization** replaces the manual 100% — an AI nightly read of effort-per-project from standups, shown on the tracker with the manual value demoted to a marked override. The **Calendar** is now a Teams-style month/week grid with expandable days.

**Recognition & feedback (Phase 4).** Company-values **badges** (admin-editable catalog) you award with a note: standard awards to your reports auto-issue, peer/leadership-tier/repeat awards route to the recipient's manager to approve. A **leaderboard** and a motion-rich **recognition wall** over issued public awards; badge strips on member profiles. **Multi-source feedback** — top-down, peer/360, upward, kudos — rated across the values, with an anonymous option (masked to everyone via one serializer; only an admin can unmask). Two AI exception features: Pulse **detects badge-worthy moments** in standups/transcripts and proposes awards with the evidence quote (approved like any AI proposal → `source=ai`), and the copilot has an **`award_badge`** tool ("recognize Hari for the 2am pipeline save").

**Admin & audit.** Manage people, emails, manager chain (cycle-proof), projects, admin/active flags. Full activity log.

---

## Stack

| Layer | Tech |
|-------|------|
| Frontend | Next.js 15, React 19, Tailwind CSS, Recharts |
| Backend | FastAPI, SQLAlchemy 2, Alembic, psycopg3 |
| AI | Strands Agents + AWS Bedrock (Claude for chat/classify, Titan v2 for embeddings) |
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
.venv/bin/alembic stamp d783a27e5e40   # mark Phase-1 baseline as already applied
.venv/bin/alembic upgrade head          # applies pgvector + the Phase-2 meeting tables
```

_Fresh DB_ (tests, Docker, staging):
```bash
.venv/bin/alembic upgrade head          # creates all tables + pgvector
```

Migration heads: `66672f358c15` (Phase 1 pgvector) → `8b50dc3489c6` (Phase 2: integrations, meetings, transcript_chunks) → `016af15533ca` (Phase 3: private_notes, talking_points, chat_sessions, chat_messages) → `70ab93b9affc` (Phase 4: company_values, badge_awards, feedback, feedback_requests) → `74edc7948741` (Phase 5: briefs, rollups, utilization_signals + allocation_manual).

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

**Embeddings run in a separate region.** Titan Text v2 (used for transcript embeddings/search) isn't available in every Claude region — e.g. it's absent in `ap-southeast-1`. Set `BEDROCK_EMBED_REGION` (default `ap-south-1`) and `BEDROCK_EMBED_MODEL_ID` (default `amazon.titan-embed-text-v2:0`) independently of the chat model. If you authenticate via `aws sso login`, install the CRT extra so boto3's login provider works: `pip install "botocore[crt]"` (already in `requirements.txt`).

**Microsoft 365 (optional, Phase 2).** Leave the `AUTH_MICROSOFT_ENTRA_ID_*` vars blank to disable — the Integrations tab shows setup guidance and the Calendar tab still works via manual paste. To enable per-user connect, register a single-tenant Entra app with delegated Graph scopes (`User.Read`, `Calendars.Read`, `OnlineMeetings.Read`, `OnlineMeetingTranscript.Read.All` — the transcript scope needs admin consent), set `AUTH_MICROSOFT_ENTRA_ID_ID/SECRET/ISSUER` and `PUBLIC_BASE_URL`, and add `${PUBLIC_BASE_URL}/api/integrations/microsoft/callback` as the redirect URI. OAuth tokens are stored Fernet-encrypted (key derived from `AUTH_SECRET`) and never returned by the API; the connect flow is CSRF-protected by a per-request nonce bound to the signed-in session.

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

**Backend (252 tests, includes the Saket privacy suite — the release gate):**
```bash
cd backend
.venv/bin/pytest -q -m "not bedrock"
```

**Live AI tests** (requires AWS credentials with Bedrock access — Claude in `AWS_REGION`, Titan in `BEDROCK_EMBED_REGION`). Covers classification, embeddings, new-project detection, and the full classify→route→embed→search pipeline:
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

## Known fast-follows (next priority)

Three list endpoints remain org-wide rather than subtree-scoped. They expose metadata only — and as of Phase 3, private-note bodies and subject ids are explicitly excluded from every one of them (note audit rows carry only `{shared}`). Subtree-scoping them is now the top fast-follow:

- Dashboard `recentAudit` is org-wide for every user (actor + action name only).
- `GET /api/audit` is manager-gated but not subtree-scoped, and rows include `detail` payloads (note/chat rows are scrubbed of bodies and subject ids; other entities' details are still org-wide).
- `GET /api/assistant/transcripts` and the meeting list show managers transcript subjects/summaries beyond their own subtree uploads. (Search, meeting detail, chunk access, **and all private-note reads** ARE subtree-scoped — verified by the Saket suite.)

## Roadmap

- **Phase 1 ✓** — FastAPI backend, cookie auth, subtree RBAC, tracker/tasks/standups, AI standup proposals, xlsx export.
- **Phase 2 ✓** — meeting layer: Calendar + Integrations tabs, classification, type-routed extraction, new-project proposals, pgvector embeddings + semantic search, Microsoft OAuth + background sync.
- **Phase 3 ✓** — manager copilot chat (RBAC-scoped tools over the search corpus), private manager notes with share-with-manager toggle, 1:1 talking points.
- **Phase 4 ✓** — recognition & feedback: company-values badges + up-chain approval + leaderboard + recognition wall, multi-source feedback (anonymous w/ admin-unmask), AI-detected recognition, copilot award tool.
- **Phase 5 ✓** — role-aware AI briefs (smart dashboard, replaces the greeting), hierarchical standup rollups (group standup → 1:1 → CEO brief, blocker→talking-point), derived utilization from standups, Teams-style calendar grid.
- **Phase 6** — deferred + optional: brief push delivery, review cycles, org-wide-list scoping, mood pulse, OKRs, agent-filed standups, MCP server, Slack/Teams posting.
