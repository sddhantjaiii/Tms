# Pulse Agent Platform — Design

**Date:** 2026-06-12
**Status:** Approved in brainstorming session (Siddhant)
**Scope:** Evolve Pulse from a tracker app into an agent-powered team-management platform: meeting intelligence, manager copilot with private notes, role-aware AI briefs, hierarchical standup rollups, and derived utilization.

---

## 1. Context

Pulse today is a monolithic Next.js 15 app (Vercel-style, Neon Postgres + Drizzle, Auth.js email+password, Bedrock via Vercel AI SDK). It has: monthly performance tracker (manual allocation % + perf score), per-member monthly tasks, morning/evening standups, transcript-paste → AI proposals (approve/reject), org-chart subtree RBAC, audit log, AI weekly digest.

Org reality this design serves: Shivam and Saket report to Siddhant (group morning standup on Teams). Siddhant reports to Satish (evening 1:1 on Teams). Leadership meetings include Satish, Priti (CEO), Prashant. All meetings are Teams calls and most have transcripts. Priti wants an AI briefing.

### Decisions locked during brainstorming

| Question | Decision |
|---|---|
| Standup capture | Teams transcripts are the source of truth; fetch and organize all meeting types (standup, 1:1, leadership, project discussions) |
| Teams access | Per-user delegated connect: each person connects their Microsoft account; Pulse sees the meetings *they* attend that have transcripts. Manual paste always remains as fallback |
| Utilization | AI-derived from standups/task updates (no extra data entry); manual % kept only as a visibly-marked override |
| Private notes visibility | Author-only by default + per-note "share with my manager" toggle. Subject **never** sees them; admins never see content |
| AI briefing | Role-aware brief for everyone, generated morning + evening, replaces the time-of-day greeting on the dashboard hero |
| Agent framework | AWS Strands Agents (Python). Bedrock auth via IAM credentials with boto3 (AWS CLI login locally; injected creds/role in containers). Bedrock bearer-token path dropped |
| Architecture | **Full Python backend**: FastAPI owns CRUD, auth, RBAC, agents, RAG, scheduling. Next.js becomes a pure frontend |
| Repo layout | Monorepo: `frontend/` + `backend/` at root; local end-to-end via docker-compose |
| Database | Neon Postgres stays (not moving), pgvector enabled on Neon for RAG |
| Hosting | Decided later; design must run fully on local Docker first |
| Hard privacy rule | In no scenario can a report (e.g., Saket) access his manager's data — enforced at the API/RBAC layer and verified by tests |

### Market research (verified, 2025–2026)

- **Hierarchical rollups are an open market gap** — no shipped tool models "team standup → manager's upward 1:1 line item." Closest: Steady Echoes (scheduled meeting-anchored briefs). Pulse's org graph + approval pipeline makes this its differentiator.
- **Utilization:** Float/Runn/Productive unanimously refuse to store a typed % — they derive it. Thresholds in common use: ≤85% green, 86–100% amber, >100% red, <70% under-allocated.
- **Private notes:** universal pattern (Lattice, PerformYard "Do Not Share", Culture Amp) — per-subject journal, default private, resurfaced at review time. Lattice blocks even super admins; Pulse matches that.
- **Briefs:** converged anatomy — *changed since last brief / blocked / people-flags / metric deltas / top-3 priorities, one page max*. Personalization = permission scoping, not tone. Citations to source rows are table stakes. (Xembly died selling briefs without a data moat; Pulse has the moat.)
- **Do NOT build:** individual engagement/sentiment scores; bossware-style activity capture; AI auto-writing perf records without human approval; meeting ingestion without participant awareness (Otter consent class action); private notes that leak anywhere (admin views, audit payloads, others' briefs).

---

## 2. Architecture

```
pulse/
├── frontend/                  # Next.js 15 — UI only, no DB access
│   └── src/                   # pages, components; all data via /api proxy
├── backend/                   # Python — FastAPI + Strands Agents
│   ├── app/
│   │   ├── api/               # routers: auth, users, projects, tasks, standups,
│   │   │   │                  #   tracker, meetings, integrations, transcripts,
│   │   │   │                  #   proposals, notes, chat, briefs, rollups, audit
│   │   ├── core/              # config, JWT auth, RBAC (recursive subtree), crypto
│   │   ├── db/                # SQLAlchemy models + Alembic migrations
│   │   ├── agents/            # Strands agents + RBAC-scoped tools
│   │   ├── pipelines/         # transcript ingest → classify → extract → embed
│   │   └── scheduler/         # APScheduler jobs: briefs, rollups, utilization, fetch
│   └── Dockerfile
├── docker-compose.yml         # frontend + backend; DATABASE_URL → Neon
└── docs/superpowers/specs/
```

- **Auth:** FastAPI issues JWT in an httpOnly cookie (email+password, admin-managed accounts as today). Next.js rewrites proxy `/api/*` → backend so cookies stay same-origin in dev, Docker, and prod. Microsoft becomes an *integration* (OAuth connect storing encrypted Graph tokens per user), not the sign-in method, until Entra sign-in is wanted.
- **Schema ownership:** moves from Drizzle to Alembic. Migration 0 is a baseline that matches the current Drizzle schema exactly (no data loss); subsequent migrations add new tables. Frontend's Drizzle/db code is deleted once ports complete.
- **AI:** all model calls through Strands with boto3 IAM credentials. `BEDROCK_MODEL_ID` stays configurable. Embeddings via a Bedrock embedding model (e.g., Titan v2, 1024-dim).
- **Scheduling:** APScheduler inside the backend process (fine for one container; swappable for cloud cron later). Jobs: morning brief, evening brief, pre-1:1 rollup, nightly utilization pass, periodic transcript fetch for connected users.
- **Migration safety:** existing Next.js server actions are ported feature-by-feature; old code path is removed only when its replacement endpoint passes tests. The app never goes dark mid-migration.

---

## 3. Data model

Existing tables (`users`, `projects`, `tasks`, `standups`, `monthlyReviews`, `transcripts`, `aiProposals`, `auditLog`) port 1:1. New tables:

| Table | Shape (essentials) | Purpose |
|---|---|---|
| `integrations` | userId, provider (`microsoft`), encrypted access/refresh tokens, scopes, status | One row per person who connects an account in the Integrations tab |
| `meetings` | ownerId, graphEventId?, subject, startsAt, endsAt, attendees jsonb, hasTranscript, transcriptId?, classification, status | Calendar tab rows; from Graph sync or manual paste. classification = `standup \| one_on_one \| leadership \| project \| other` |
| `transcriptChunks` | transcriptId, chunkIdx, text, embedding vector(1024), meta jsonb | RAG corpus (pgvector) |
| `privateNotes` | authorId, subjectId, body, noteDate, sharedWithManager bool default false, createdVia (`chat`\|`ui`) | Manager's private journal per report |
| `briefs` | recipientId, date, kind (`morning`\|`evening`), contentMd, sourceRefs jsonb | Generated briefs; every bullet carries `{entity, entityId}` citations |
| `rollups` | managerId, date, summaryMd, sourceStandupIds[], status (`draft`\|`approved`) | Team-day draft for the manager's upward 1:1 |
| `talkingPoints` | ownerId, withUserId, body, sourceType?, sourceId?, resolved | 1:1 agenda items; blockers/flags auto-insert here |
| `utilizationSignals` | userId, date, projectId?, effortPct, rationale, sourceStandupId? | Nightly AI effort split; monthly utilization = aggregate |
| `chatSessions` / `chatMessages` | userId, role, content, toolCalls jsonb | Copilot history |

New `aiProposals.kind`: `new_project` (payload: proposed name, description, owner). `monthlyReviews.allocationPct` becomes derived-by-default with an explicit `allocationManual` override flag.

### Privacy matrix (enforced in `core/rbac.py`; every endpoint AND every agent tool passes through it)

| Data | Saket (report) | Siddhant (his manager) | Satish/Priti (up-chain) | Admin flag |
|---|---|---|---|---|
| Saket's standups/tasks | ✅ own | ✅ | ✅ | ✅ |
| Siddhant's private note on Saket | ❌ never | ✅ author | Satish only, and only if note shared (toggle = author's **direct** manager, not the whole chain) | ❌ content never |
| Siddhant's rollups/briefs | ❌ | ✅ own | ✅ approved rollups | ❌ |
| Leadership meeting transcript | ❌ | only if attendee or up-chain of one | ✅ | ❌ |
| RAG search results | filtered to own visible rows | subtree-filtered | subtree-filtered | — |

Hard rules:
1. **RAG pre-filters chunks by the viewer's transcript visibility before the LLM sees them** — leakage prevented at the prompt level, not the UI level.
2. `auditLog` records that a private note was created/edited but **never its content**.
3. Private notes appear in no prompt except briefs generated for their author (and the author's manager, for shared notes only).
4. A report can never read upward or sideways: every list/query endpoint scopes by the viewer's subtree.
5. Every ❌ in the matrix is a pytest assertion (the "Saket suite") and a release gate.

---

## 4. Agents & feature flows

All agents live in `backend/app/agents/`, built on Strands, with tools that take the calling user's identity and run through RBAC.

1. **Transcript Pipeline** (`pipelines/`): trigger = calendar auto-fetch or manual paste. Steps: classify meeting type (title + attendees + content) → type-matched extractor (standup → standup entries/task updates/new tasks, as today; 1:1 → rollup-relevant points + talking points; project discussion → **new-project detection** creating `aiProposals.kind='new_project'`) → chunk + embed to `transcriptChunks`. Everything is a proposal; nothing mutates real data without approval. Applied changes keep the `AI` audit tag.
2. **Manager Copilot** (Chat tab): available to every user — tools simply degrade to the viewer's scope (Saket's copilot sees only his own data; `record_private_note` requires having reports). Strands agent with tools — `record_private_note` (natural language → confirm → insert), `query_team_data` (NL over standups/tasks/reviews in viewer's subtree), `search_transcripts` (RAG, citations to meetings), `generate_brief_now`, `add_talking_point`. Tool calls are visible in the chat UI.
3. **Brief Generator** (scheduled morning + evening): one generator parameterized by recipient subtree — Priti org-wide, Siddhant his team, Saket his own day. Anatomy: changed-since-last-brief / blocked / worth-a-conversation flags / metric deltas / top-3. Every line cites sources; people-flags framed as conversation prompts, never scores. Replaces the `new Date().getHours()` greeting hero.
4. **Rollup Agent** (scheduled before the evening 1:1): drafts "your team's day" from that day's report standups, with citations; manager approves/edits; only approved rollups are visible up-chain or used in upward briefs.
5. **Utilization Analyzer** (nightly): per person, reads the day's standups + task updates → `utilizationSignals` (effort split per project + one-line rationale). Tracker displays derived % with thresholds (≤85% green, 86–100% amber, >100% red, <70% under-allocated) and trend; manual override is allowed but visibly marked "manual."

**Frontend additions:** Calendar tab (meetings from connected accounts, transcript status, click → import/paste, classification badge), Integrations tab (Microsoft connect; SharePoint slot reserved), Chat tab (copilot), dashboard hero = AI brief, private-notes panel on each team member page (visible to authors only) + notes resurfacing inside the monthly review editor.

---

## 5. Build phases

Each phase ships and is usable on its own; later phases depend on earlier ones.

| Phase | Contents | Exit criteria |
|---|---|---|
| **1. Foundation** | Repo split (`frontend/`/`backend/`), FastAPI scaffold, Alembic baseline, JWT auth, port all CRUD endpoints + RBAC, frontend rewired to API, docker-compose, port existing transcript extraction + weekly digest into Strands | Full current feature set works end-to-end on local Docker against Neon; Saket privacy suite green |
| **2. Meeting layer** | Integrations tab + Microsoft OAuth (delegated), Calendar tab, transcript auto-fetch, classification + type-routed extraction, new-project proposals, pgvector embeddings | A connected user's transcribed meetings appear, classify, and produce proposals; corpus searchable |
| **3. Copilot + private notes** | Chat tab with tools, `privateNotes` (chat + UI), share toggle, resurfacing in monthly review editor | "Record private feedback about Shivam…" works via chat; notes invisible per matrix |
| **4. Briefs + rollups** | Role-aware morning/evening briefs replacing greeting, rollup chain for the 1:1, blockers → talking points | Priti opens Pulse to a cited org-wide brief; Siddhant gets a pre-1:1 team rollup to approve |
| **5. Utilization** | Nightly analyzer, derived tracker %, YTD per-person views (Excel parity incl. YTD rate/avg score), xlsx export updated | Tracker shows derived utilization with trend; manual % only as marked override |

**Testing:** pytest per phase (RBAC/privacy suite is a hard gate), Playwright e2e against docker-compose for: login, standup entry, transcript import → approve → data lands, chat note recording, brief rendering.

---

## 6. Out of scope (this design) / future ideas

Deliberately deferred — candidates for later brainstorms:

- Microsoft Entra **sign-in** (the integration tokens land first; SSO later just fills env vars)
- SharePoint/email ingestion beyond the reserved integration slot
- Org-wide application-permission Graph access (auto-ingest meetings nobody connected)
- MCP server exposing Pulse data to external Claude clients
- Agent-filed standups (`source='agent'` posts from Claude Code/CI)
- Optional one-tap mood pulse on evening standups (aggregate-only, per research warnings)
- Planned-vs-actual hours variance (confirm-to-log), goal/OKR tracking, review cycles
- Email/Teams push delivery of briefs (in-app only first)

**Never build** (per research): individual engagement/sentiment scores, passive activity monitoring (screenshots/keystrokes/app time), AI auto-publishing performance records, transcript capture without participant awareness.
