# Phase 5 — Briefs, Rollups, Utilization & Calendar (parallel build)

> Executed by a Workflow: serial **Foundation** (locks every contract) → parallel **backend fan-out** → parallel **frontend fan-out** → serial **Verify** (incl. Playwright on every page). Fan-out tasks ONLY fill disjoint files and import locked contracts; never edit `models.py`/`main.py`/`types.ts`/`layout.tsx`/`scheduler/`; never run git; run pytest ONLY against the `:5434` build DB (`TEST_DATABASE_URL=postgresql+psycopg://postgres:test@localhost:5434/postgres`) — never `:5433` (the user is live-testing there).

**Goal:** role-aware AI briefs (smart dashboard, replacing the greeting), hierarchical standup rollups, derived utilization, and a Teams-style calendar UI.

**Spec:** `docs/superpowers/specs/2026-06-13-phase-5-briefs-rollups-utilization-calendar-design.md`. **Builds on** Phases 1-4 (`main`), 208 tests, alembic head `70ab93b9affc`.

---

## CONTRACT (Foundation locks; fan-out imports, never redefines)

### Tables + columns (append to `backend/app/db/models.py`)
```python
class Brief(Base):
    __tablename__ = "briefs"
    id: Mapped[uuid.UUID] = uuid_pk()
    recipient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    brief_date: Mapped[date] = mapped_column(Date, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)  # morning | evening
    content_md: Mapped[str] = mapped_column(Text, nullable=False)
    source_refs: Mapped[list | None] = mapped_column(JSONB)   # [{entity, entityId, label}]
    generated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, server_default=text("now()"))
    __table_args__ = (UniqueConstraint("recipient_id", "brief_date", "kind", name="briefs_recipient_date_kind_idx"),)

class Rollup(Base):
    __tablename__ = "rollups"
    id: Mapped[uuid.UUID] = uuid_pk()
    manager_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    roll_date: Mapped[date] = mapped_column(Date, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False, default="evening", server_default="evening")
    summary_md: Mapped[str] = mapped_column(Text, nullable=False)
    source_standup_ids: Mapped[list | None] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="draft", server_default="draft")  # draft | approved
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, server_default=text("now()"))
    __table_args__ = (UniqueConstraint("manager_id", "roll_date", "kind", name="rollups_manager_date_kind_idx"),)

class UtilizationSignal(Base):
    __tablename__ = "utilization_signals"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    signal_date: Mapped[date] = mapped_column(Date, nullable=False)
    project_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL"))
    project_name: Mapped[str | None] = mapped_column(Text)
    effort_pct: Mapped[int] = mapped_column(Integer, nullable=False)
    rationale: Mapped[str | None] = mapped_column(Text)
    source_standup_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, server_default=text("now()"))
    __table_args__ = (Index("utilsig_user_date_idx", "user_id", "signal_date"),)
```
Add columns: `users.allocation_manual: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))` and the same on `monthly_reviews`. (Default True = preserve today's manual values as overrides.)

### Shared service `backend/app/services/insights.py` (Foundation creates with serializers + LOCKED function signatures; units fill the bodies they own)
```python
def brief_out(b) -> dict: {id, recipientId, briefDate, kind, contentMd, sourceRefs, generatedAt}
def rollup_out(r) -> dict: {id, managerId, rollDate, kind, summaryMd, sourceStandupIds, status, approvedAt, createdAt}
def utilization_out(user_id, month, derived_pct, manual, manual_pct, by_project, rationale) -> dict:
    {userId, month, derivedPct, manual, manualPct, byProject:[{projectName,effortPct,rationale}], }
```
Locked signatures (bodies implemented by the owning unit, but the SIGNATURE + return shape are fixed here so callers/scheduler don't drift):
- `compute_utilization_for_user(db, user, day) -> int`  (5A — writes UtilizationSignal rows for that day, returns count)
- `derived_allocation(db, user_id, month) -> dict`       (5A — aggregate; returns utilization_out shape)
- `generate_rollup(db, manager, day, kind="evening") -> Rollup`  (5B)
- `generate_brief(db, recipient, day, kind) -> Brief`    (5C)
- `people_flags(db, manager) -> list[dict]`              (5C — [{userId,userName,flag,detail}])

### Scheduler (Foundation writes the jobs + registration; they call the locked service fns)
`app/scheduler/jobs.py` add: `def nightly_utilization()`, `def morning_briefs()`, `def evening_briefs()`, `def pre_one_on_one_rollups()` — each opens a `SessionLocal()`, iterates active users / managers, calls the matching service fn in try/except, commits. `app/scheduler/__init__.py` `start_scheduler()`: gate on a new setting `SCHEDULER_ENABLED` (default True; conftest sets False) — register cron jobs: utilization 02:00, morning_briefs 08:00, evening_briefs 18:00, pre_one_on_one_rollups 17:30 (APScheduler CronTrigger, `APP_TIMEZONE`). Keep the existing microsoft sync job. Add `SCHEDULER_ENABLED: bool = True` to `app/core/config.py` and set it false in conftest env.

### API surface (routers Foundation stubs + registers; units fill)
| Method & path | Who | Returns |
|---|---|---|
| `GET /api/brief?kind=morning\|evening` | any | the caller's cached brief (`brief_out`) or null |
| `POST /api/brief/refresh?kind=` | any | regenerate the caller's brief now → `brief_out` |
| `GET /api/rollups?date=` | manager | the caller's rollups (`rollup_out`) |
| `POST /api/rollups/generate?date=&kind=` | manager | draft rollup → `rollup_out` |
| `POST /api/rollups/{id}/approve` `{summaryMd?}` | owner | approve (+edit) → `{ok}` |
| `GET /api/utilization?userId=&month=` | self or manager-of | `utilization_out` |
| `POST /api/utilization/recompute?userId=&date=` | manager | recompute → `{signals}` |
| `GET /api/calendar?month=` | manager | meetings grouped by day `[{date, meetings:[meeting_out]}]` |

### Frontend `types.ts` (Foundation appends)
```ts
export type ApiBrief = { id:string; recipientId:string; briefDate:string; kind:string; contentMd:string; sourceRefs:{entity:string;entityId:string;label:string}[]|null; generatedAt:string };
export type ApiRollup = { id:string; managerId:string; rollDate:string; kind:string; summaryMd:string; sourceStandupIds:string[]|null; status:string; approvedAt:string|null; createdAt:string };
export type ApiUtilization = { userId:string; month:string; derivedPct:number|null; manual:boolean; manualPct:number; byProject:{projectName:string;effortPct:number;rationale:string|null}[]; };
export type ApiCalendarDay = { date:string; meetings:ApiMeeting[] };
```

### Nav + action files (Foundation)
- Nav: add `{ href:"/rollups", label:"Rollups", icon:<Layers/> }` to the manager section. (Briefs render on the dashboard; calendar already in nav; utilization shows on tracker.)
- Create `frontend/src/app/insights-actions.ts` with proxies: `refreshBrief()` POST /api/brief/refresh; `generateRollup(formData)` POST /api/rollups/generate; `approveRollup(formData)` POST /api/rollups/{id}/approve; `recomputeUtilization(formData)` POST /api/utilization/recompute.

### Seed/conftest
Foundation adds a conftest helper `seed_standups_for_util(db, org)` that inserts a couple of standups so utilization/rollup unit tests have input. No prod seed change.

---

## Task F — FOUNDATION (serial)
Do all of the CONTRACT: 3 models + 2 columns; `insights.py` serializers + stubbed service fns (raise NotImplementedError bodies are fine for the ones units own, BUT define the exact signatures); the scheduler jobs + `SCHEDULER_ENABLED` gate (+ conftest sets it false); router stubs `app/api/briefs.py`, `app/api/rollups.py`, `app/api/utilization.py`, `app/api/calendar.py` registered in main.py; TS types; nav; `insights-actions.ts`; conftest helper. Generate the migration on the **:5434** scratch is in use — use a throwaway on **:5439** (`docker run -d --name p5-mig -p 5439:5432 ...`), down_revision must be `70ab93b9affc`, 3 tables + 2 alter-columns, round-trip. Test `tests/test_models_phase5.py` (tables/columns exist; serializers shape). Run pytest against :5434, tsc clean. Return `{ok, migrationRev, testCount}`.

## BACKEND FAN-OUT (parallel; disjoint; pytest→:5434 only; no git)
- **B1 utilization** — `app/agents/utilization.py` (`analyze_effort(standup_text, project_names) -> list[EffortItem{projectName,effortPct,rationale}]`, Strands structured, conservative, sums≈100); fill `compute_utilization_for_user` + `derived_allocation` in insights.py (you own those two fns); `app/api/utilization.py` (GET/recompute). Tests `tests/test_utilization.py` (analyzer monkeypatched): recompute writes signals; derived_allocation aggregates; GET scoped (self/manager); manual-override flag respected. Owns: `app/agents/utilization.py`, `app/api/utilization.py`, and the two util fn bodies in insights.py (edit only those — coordinate by editing only your functions).
- **B2 rollups** — `app/agents/rollup.py` (`summarize_team_day(team_text, member_names) -> RollupSummary{summaryMd}`); fill `generate_rollup` in insights.py; `app/api/rollups.py` (generate/list/approve); blocker→talking-point: in generate_rollup, for each source standup with blockers, insert a Phase-3 TalkingPoint(owner=manager, with_user=the report, source_type='blocker'). Tests `tests/test_rollups.py` (agent monkeypatched): generate draft with citations; approve (+edit); only owner approves; blocker creates a talking point; Saket can't generate/read others'. Owns: `app/agents/rollup.py`, `app/api/rollups.py`, `generate_rollup` body in insights.py.
- **B3 briefs** — `app/agents/brief.py` (`write_brief(context_md, audience) -> BriefContent{contentMd}`); fill `generate_brief` + `people_flags` in insights.py (generate_brief gathers: subtree standups/tasks/reviews + approved rollups + derived utilization + the recipient's OWN private notes via `visible_notes_about` (recipient as author) + people_flags, builds context_md, calls write_brief, persists with source_refs = the gathered entity ids); `app/api/briefs.py` (GET + refresh). Tests `tests/test_briefs.py` (agent monkeypatched): refresh creates+caches a brief; GET returns cached; subtree-scoped (Saket's brief = his own world); people_flags detects a recurring blocker; a private note about someone else NEVER appears in a non-author's brief context. Owns: `app/agents/brief.py`, `app/api/briefs.py`, `generate_brief`+`people_flags` bodies in insights.py.
- **B4 calendar** — `app/api/calendar.py`: `GET /api/calendar?month=` returns meetings (owner in subtree) grouped by day for the month `[{date, meetings:[...]}]`, reusing the meeting serialization shape from `app/api/meetings.py` (import or replicate the dict). Manager-gated. Tests `tests/test_calendar.py`: grouped days; subtree-scoped; empty month ok. Owns: `app/api/calendar.py`.

FILE OWNERSHIP (no shared-file edits in parallel): `insights.py` holds ONLY the serializers (Foundation). Each backend unit owns its OWN service file — Foundation creates stubs `app/services/util_svc.py`, `rollup_svc.py`, `brief_svc.py` (functions raising NotImplementedError, matching the locked signatures); B1 fills util_svc.py, B2 rollup_svc.py, B3 brief_svc.py. Routers + scheduler import from these svc files (Foundation wires the imports to the stubs so nothing breaks at Foundation time). Disjoint: each unit edits exactly its agent file + its svc file + its router file.

## FRONTEND FAN-OUT (parallel; disjoint; no git)
- **FE1 smart dashboard** — edit `frontend/src/app/(app)/page.tsx`: replace the `Good morning` PageHeader hero with the cached brief (fetch `/api/brief?kind=`, pick morning before noon else evening) rendered as markdown (use a tiny inline md→html or a simple line renderer — no new dep; render **bold**, bullets, headings) inside a Card with a **Refresh** button (client component `brief-hero.tsx` calling refreshBrief) and a sources list (sourceRefs → links to /team/{id}, /tasks, /calendar). Keep all existing stats/charts below. Owns: page.tsx + `components/brief-hero.tsx`.
- **FE2 calendar UI** — replace `frontend/src/app/(app)/calendar/page.tsx` + new `components/calendar/month-grid.tsx`, `day-panel.tsx`, `meeting-detail.tsx`, `import-modal.tsx`: a month grid (default) + week toggle, prev/next nav, day cells showing classification-colored meeting chips (+N more), click a day → day panel, click a meeting → detail (reuse `/api/meetings/{id}`), an "Add / import" modal wrapping the existing MeetingImport. Fetch `/api/calendar?month=`. Distinctive, clean, Teams/Outlook-like. Owns: the calendar page + components/calendar/*. (The old MeetingImport component stays; reuse it in the modal.)
- **FE3 utilization display** — edit `frontend/src/app/(app)/tracker/page.tsx` and the member page is FE-owned by FE4 below — so FE3 edits ONLY tracker/page.tsx: show the **derived %** (fetch `/api/utilization` per visible member for the month) next to the manual value with trend colors (≤85 green/86-100 amber/>100 red/<70 under) and a small "manual override" tag when `manual`. Owns: tracker/page.tsx + `components/utilization-bar.tsx`.
- **FE4 rollups UI** — new `frontend/src/app/(app)/rollups/page.tsx` + `components/rollup-panel.tsx`: manager generates today's rollup (generateRollup), sees the draft summary with cited standups, edits + approves (approveRollup). Owns: rollups page + component.

## VERIFY (serial)
- **V1 Saket gates** — append to `test_privacy_saket.py`: Saket's `/api/brief` = his own world (no teammate data, no others' private notes); Saket can't GET another's brief/rollup; Saket can't generate/approve rollups (403); Saket's `/api/utilization` shows only himself; people-flags never expose to a non-manager. Run the whole privacy suite green (against :5434).
- **V2 backend green** — `cd backend && TEST_DATABASE_URL=…5434 .venv/bin/pytest -q -m "not bedrock"` → fix until green.
- **V3 frontend green** — tsc + build, fix until clean.
- **V4 Playwright EVERY page/component** — extend `frontend/e2e/` with a spec that logs in and visits and asserts a key element on EACH page: `/` (brief hero present), `/standups`, `/tasks`, `/tracker` (utilization bars), `/team` + a member page (badges + notes + utilization), `/calendar` (month grid + open a day + a meeting), `/recognition`, `/feedback`, `/wall`, `/rollups` (generate+approve), `/chat` (send a message), `/assistant`, `/audit`, `/integrations`, `/admin`. Run against the built app (the controller will run the stack). Return the pass count.
- **V5 review** — adversarial: contract consistency (serializers↔TS), brief privacy (no foreign private notes; subtree scope), rollup approve gate, utilization scope, scheduler gated in tests, migration integrity.

## Controller (after the workflow): live-AI checks for the 3 agents, Docker e2e, Playwright run, per-slice commits, merge.

## Self-review
- Every serializer field ↔ TS type. Service signatures fixed in Foundation; scheduler + routers + units all call the same fns. Briefs consume `visible_notes_about(recipient, …)` so only the recipient's own notes ever enter their brief — never a foreign note. Disjoint file ownership listed per task; insights.py functions are split by owner (B1/B2/B3 edit only their fns).
