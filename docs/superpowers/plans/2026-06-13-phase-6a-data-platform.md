# Phase 6A — Data & Platform (parallel build)

> Workflow: serial **Foundation** (locks contracts) → parallel **backend** + **frontend** fan-out (disjoint files, import locked contracts) → serial **Verify** (Saket gates, pytest, tsc/build, review). Fan-out NEVER edits `models.py`/`main.py`/`types.ts`/`layout.tsx`, never runs git, runs pytest ONLY with `TEST_DATABASE_URL=postgresql+psycopg://postgres:test@localhost:5434/postgres`.

**Goal:** the remaining "smaller deferred + optional" data/platform features — mood pulse, planned-vs-actual hours, OKRs/goals, agent-filed standups, subtree-scoping the 3 org-wide list endpoints, and unifying the old Assistant paste path into the meeting pipeline.

**Builds on:** Phases 1-5 (`main`), 252 tests, alembic head `74edc7948741`. Reuses users/projects/RBAC/audit/standups/tasks; serializer pattern; api() proxy; conftest (`org`, `login`, `seed_values`).

---

## CONTRACT (Foundation locks)

### New tables + columns (append to `backend/app/db/models.py`)
```python
class Goal(Base):  # OKRs / goals
    __tablename__ = "goals"
    id = uuid_pk()
    owner_id: FK users CASCADE, notnull
    title: Text notnull
    description: Text nullable
    target_date: Date nullable
    status: Text default "active" server_default "active"   # active | done | dropped
    created_at, updated_at: DateTime default utcnow / now()
    owner = relationship()
    __table_args__ = (Index("goals_owner_status_idx", "owner_id", "status"),)

class GoalCheckin(Base):
    __tablename__ = "goal_checkins"
    id = uuid_pk()
    goal_id: FK goals CASCADE, notnull
    by_user_id: FK users SET NULL, nullable
    progress_pct: Integer notnull          # 0-100
    note: Text nullable
    created_at: DateTime default utcnow/now()
    __table_args__ = (Index("checkins_goal_idx", "goal_id"),)

class AgentKey(Base):  # API keys for agent-filed standups
    __tablename__ = "agent_keys"
    id = uuid_pk()
    user_id: FK users CASCADE, notnull     # the human the agent files standups AS
    key_hash: Text notnull                 # sha256 of the raw key
    label: Text nullable
    active: Boolean default True server_default true
    created_at: DateTime; last_used_at: DateTime nullable
    user = relationship()
    __table_args__ = (Index("agentkeys_user_idx", "user_id"),)
```
Columns: `standups.mood` (Integer nullable, 1-5), `tasks.estimate_hours` (Numeric(6,1) nullable), `tasks.actual_hours` (Numeric(6,1) nullable).

### Shared serializers `backend/app/services/goals_svc.py` (Foundation: serializers + stubs)
```python
def goal_out(g, checkins=None) -> {id, ownerId, ownerName, title, description, targetDate, status, latestProgress, checkins:[checkin_out]}
def checkin_out(c) -> {id, goalId, byUserId, progressPct, note, createdAt}
```
`tasks.task_out` already exists in `app/api/tasks.py` — Foundation EXTENDS its dict to add `estimateHours`, `actualHours`, `hoursVariance` (actual-estimate when both present) — edit that one serializer in Foundation so all task readers get the fields.

### API surface (routers Foundation stubs + registers; units fill)
| Method & path | Who | |
|---|---|---|
| `GET /api/goals?ownerId=` | self or manager-of | `[goal_out]` |
| `POST /api/goals` `{title,description?,targetDate?}` | self (own goals) | `goal_out` |
| `PATCH /api/goals/{id}` `{title?,description?,targetDate?,status?}` | owner | `{ok}` |
| `POST /api/goals/{id}/checkin` `{progressPct,note?}` | owner or manager-of-owner | `checkin_out` |
| `POST /api/agent-keys` `{label?}` | self | `{id, key}` (raw key shown ONCE) |
| `GET /api/agent-keys` / `DELETE /api/agent-keys/{id}` | self | list (no hashes) / `{ok}` |
| `POST /api/agent/standup` (header `X-Agent-Key`) `{date,kind,yesterday?,today?,blockers?}` | agent key | creates a standup `source='agent'` for the key's user |
| `PATCH /api/standups/{id}/mood` `{mood}` or mood on the standup upsert | self | set 1-5 |
| `GET /api/mood?from=&to=` | manager | aggregate team mood trend (avg per day, never per-person to a non-self) |

Org-scoping fixes (no new routes — tighten existing): `GET /api/audit` subtree-scope (actor in `visible_user_ids` OR entity within subtree) + keep admins global; dashboard `recentAudit` same; `GET /api/assistant/transcripts` scope to uploads by visible users.

Paste-unify: `POST /api/assistant/transcripts` (the old paste path) routes through `app.services.ingest.ingest_transcript` so pasted transcripts ALSO get classified/embedded/become meetings (keep returning the proposal summary the Assistant UI expects).

### Frontend `types.ts` (Foundation appends)
```ts
export type ApiGoal = { id:string; ownerId:string; ownerName:string; title:string; description:string|null; targetDate:string|null; status:string; latestProgress:number|null; checkins:ApiCheckin[] };
export type ApiCheckin = { id:string; goalId:string; byUserId:string|null; progressPct:number; note:string|null; createdAt:string };
export type ApiAgentKey = { id:string; label:string|null; active:boolean; createdAt:string; lastUsedAt:string|null };
export type ApiMoodPoint = { date:string; avgMood:number; count:number };
```
And extend `ApiTask` with `estimateHours:number|null; actualHours:number|null; hoursVariance:number|null`.

### Nav + actions (Foundation)
- Nav: add `{ href:"/goals", label:"Goals", icon:<Target/> }` to the BASE nav.
- `frontend/src/app/goals-actions.ts`: `createGoal`, `updateGoal`, `checkinGoal`, `createAgentKey`, `deleteAgentKey`. Extend `frontend/src/app/actions.ts` updateTask to also send estimateHours/actualHours (edit that one action).

---

## Task F — FOUNDATION (serial)
Models (3 tables + 3 columns); `goals_svc.py` serializers + stubs; extend `task_out` in `app/api/tasks.py` with the hours fields; `app/services/agent_auth.py` stub (hash/verify an agent key) + `app/core/security.py` reuse for hashing; router stubs `app/api/goals.py`, `app/api/agent_keys.py`, `app/api/mood.py` registered in main.py; TS types + ApiTask extension; nav; `goals-actions.ts`; conftest: nothing new needed. Migration on a throwaway :5440 container, down_revision `74edc7948741`, round-trip. Test `tests/test_models_phase6a.py`. Run pytest on :5434 (the conftest-wiring :5433 test failing is expected), tsc clean. Return `{ok, migrationRev, testCount}`.

## BACKEND FAN-OUT (parallel; disjoint; pytest→:5434; no git)
- **B1 goals/OKRs** — `app/api/goals.py`: GET (self or manager-of owner via can_view), POST (own goals only), PATCH (owner), checkin (owner or manager-of-owner). Fill goal_out's latestProgress from the most recent checkin. Tests `tests/test_goals.py`: create/list/patch own; manager sees report's goals + can checkin; peer 403; checkin updates progress. Owns: `app/api/goals.py`, `tests/test_goals.py`, the goal service bodies in goals_svc.py (only the goal fns).
- **B2 agent standups** — fill `app/services/agent_auth.py` (generate_key()->raw+hash, verify(db, raw)->User|None updating last_used_at); `app/api/agent_keys.py` (POST create returns raw key once, GET list, DELETE); `app/api/agent_standup.py` registered separately OR put `POST /api/agent/standup` in agent_keys.py — it reads `X-Agent-Key` header, resolves the user, upserts a Standup(source='agent') for that user/date/kind. Tests `tests/test_agent_standup.py`: create key (raw shown once); the raw key files a standup as the user (source='agent'); a bad key 401; deleting the key revokes it. Owns: `app/services/agent_auth.py`, `app/api/agent_keys.py`, `tests/test_agent_standup.py`.
- **B3 mood** — add mood to the standup upsert path (`app/api/standups.py` StandupIn gains `mood:int|None`, clamped 1-5, written on upsert) and a `GET /api/mood?from=&to=` in `app/api/mood.py` returning `[{date, avgMood, count}]` over the caller's subtree (manager-gated; never exposes an individual's mood to a non-self — only the daily average). Tests `tests/test_mood.py`: set mood via upsert; aggregate returns per-day averages; subtree-scoped. Owns: `app/api/standups.py` (the mood addition only), `app/api/mood.py`, `tests/test_mood.py`.
- **B4 planned-vs-actual** — `app/api/tasks.py` TaskCreate/TaskUpdate gain `estimateHours`/`actualHours` (Numeric); written on create/update; `task_out` already extended by Foundation. Tests `tests/test_task_hours.py`: set estimate+actual; variance computed; existing task tests still pass. Owns: the estimate/actual handling in `app/api/tasks.py` create/update (NOT the serializer — Foundation did that), `tests/test_task_hours.py`.
- **B5 org-scoping** — tighten `app/api/audit.py` (subtree-scope: actor_id in visible_user_ids OR admin), `app/api/dashboard.py` recentAudit (same), `app/api/assistant.py` recent_transcripts (uploads by visible users only). Tests `tests/test_scoping.py`: a non-admin manager's /api/audit excludes actions by users outside the subtree; admin still sees all; transcripts scoped. Owns: the scoping edits in audit.py/dashboard.py/assistant.py (recent_transcripts only), `tests/test_scoping.py`. (NOTE B5 edits assistant.py recent_transcripts; B6 edits assistant.py process_transcript — coordinate: B5 touches ONLY recent_transcripts/list, B6 touches ONLY the paste/import handler. If risk, B6 instead adds a new helper and B5 stays in audit/dashboard — see B6.)
- **B6 paste-unify** — make the old `POST /api/assistant/transcripts` paste path go through `app.services.ingest.ingest_transcript` (so pasted transcripts get classified + embedded + a meeting row) while still returning `{ok, transcriptId, proposalCount}` for the Assistant UI. Cleanest: in `app/api/assistant.py` process_transcript, after building raw text, call ingest_transcript(owner=me, raw_text, subject, meeting_date, source='paste') and return its counts. Tests `tests/test_paste_unify.py` (monkeypatch ingest's AI bits): pasting a transcript creates a meeting + proposals via the ingest pipeline. Owns: `app/api/assistant.py` process_transcript handler ONLY, `tests/test_paste_unify.py`. COORDINATION: B5 and B6 both edit assistant.py but DIFFERENT functions (B5: recent_transcripts; B6: process_transcript). To be safe, B6 runs and B5 does assistant.py's recent_transcripts; if the workflow can't guarantee no-collision, MERGE B5+B6's assistant.py edits into B6 and B5 covers only audit.py+dashboard.py. The plan's safest form: **B5 = audit.py + dashboard.py only; B6 = ALL assistant.py edits (recent_transcripts scoping + paste-unify)**. Use THAT split.

## FRONTEND FAN-OUT (parallel; disjoint; no git)
- **FE1 goals page** — `app/(app)/goals/page.tsx` + `components/goals/{goal-list,goal-form,checkin-form}.tsx`: list my goals + (manager) my reports' goals, create a goal, check in with progress, see progress bars. Uses goals-actions + ApiGoal/ApiCheckin. Owns those new files.
- **FE2 task hours** — edit the task table component (`frontend/src/components/task-table.tsx`) to show/edit estimateHours + actualHours + a variance chip. Owns ONLY task-table.tsx.
- **FE3 mood + agent keys** — add a mood selector (1-5 emoji/buttons) to the standup form (`frontend/src/app/(app)/standups/page.tsx` or its form component — find it) and a team-mood mini-trend for managers; add an "Agent keys" section to the integrations page (`app/(app)/integrations/page.tsx`) to create/revoke keys (raw key shown once). Owns: the standup form file + integrations/page.tsx + a small components/mood-picker.tsx. (Confirm exact standup form file first.)

## VERIFY (serial)
- **V1 Saket gates** — append: Saket can't see a manager's goals/checkins he isn't owner/manager of; Saket can't create an agent key for someone else; an agent key only files standups as ITS user; mood aggregate never exposes an individual's mood to a non-self; the org-scoping fix means Saket's /api/audit (he's not a manager → already 403) and a mid-manager doesn't see out-of-subtree audit rows; paste-unify keeps RBAC. Run the whole privacy suite (`:5434`) green.
- **V2 backend green** (`:5434`, ignore the known :5433 wiring test). **V3 tsc+build green.** **V4 review** (contracts, scoping correctness, agent-key hashing never stores raw, mood privacy, migration integrity).

## Self-review
Serializers↔TS verified. agent_keys store only sha256 hashes; raw key shown once. mood aggregate is day-average only (no per-person leak to non-self). B5/B6 split avoids assistant.py collision (B6 owns all assistant.py). Goal checkin allowed by owner or manager-of-owner; goals visible to owner + manager via can_view.
