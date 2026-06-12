# Phase 4 — Recognition & Feedback Implementation Plan (parallel build)

> **For agentic workers:** This plan is executed by a Workflow that runs a serial **Foundation** task, then **parallel fan-out** tasks on disjoint files, then a serial **Verify** phase. The Foundation locks every contract (models, serializers, Pydantic schemas, TS types, router stubs, nav, seed). Fan-out tasks ONLY fill pre-created disjoint files and IMPORT the locked contracts — they must never redefine a type, edit `models.py`, `main.py`, `types.ts`, or `layout.tsx`, or run `git`.

**Goal:** Integrate the Klypup recognition prototype into Pulse — company-values badges, multi-source feedback (top-down/peer/upward/kudos), up-chain approval, leaderboard, recognition wall, AI-detected recognition, and a copilot award tool — across three slices (4A core recognition · 4B feedback · 4C exception features), all in one build.

**Architecture:** Reuses users/projects/RBAC/audit/AI-proposals/copilot. Four new tables. A single shared `app/services/recognition.py` holds every serializer (so response shapes can't drift) and the approval-rule + anonymity-masking logic. Frontend `types.ts` mirrors those serializers exactly. Routers are pre-stubbed and registered in Foundation; fan-out fills them.

**Tech Stack:** FastAPI, SQLAlchemy 2.0 + Alembic, Strands Agents (copilot tool, detection agent), Bedrock; Next.js 15, Tailwind, Framer-Motion-free CSS motion for the wall.

**Spec:** `docs/superpowers/specs/2026-06-13-phase-4-recognition-feedback-design.md`.

**Builds on:** Phases 1-3 (merged, `main`). 157 backend tests. Alembic head `016af15533ca`. Conftest fixtures (`db`, `org`=priti←satish←siddhant←{shivam,saket,paras}, `client`, `login`). Patterns: serializer fns like `note_out`/`task_out`; `api()` proxy; per-feature action files; `_apply_approval` in `app/api/assistant.py`; copilot tools in `app/agents/copilot_tools.py`.

---

## CONTRACT (locked by Foundation — every fan-out task imports these, never redefines them)

### Tables (append to `backend/app/db/models.py`, before `MONTHLY_STATUSES`)

`company_values` is named to avoid the SQL reserved word `values`. The API path stays `/api/values`.

```python
class CompanyValue(Base):
    __tablename__ = "company_values"
    id: Mapped[uuid.UUID] = uuid_pk()
    key: Mapped[str] = mapped_column(Text, nullable=False)
    label: Mapped[str] = mapped_column(Text, nullable=False)
    icon: Mapped[str] = mapped_column(Text, nullable=False)          # tabler icon name, e.g. "ti-heart"
    color_class: Mapped[str] = mapped_column(Text, nullable=False)   # e.g. "bdg-blue"
    tier: Mapped[str] = mapped_column(Text, nullable=False, default="standard",
                                      server_default="standard")     # standard | leadership
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True,
                                         server_default=text("true"))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0,
                                            server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    __table_args__ = (UniqueConstraint("key", name="company_values_key_idx"),)


class BadgeAward(Base):
    __tablename__ = "badge_awards"
    id: Mapped[uuid.UUID] = uuid_pk()
    from_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    to_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    value_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("company_values.id", ondelete="CASCADE"), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[dict | None] = mapped_column(JSONB)  # {sourceType, sourceId, quote}
    status: Mapped[str] = mapped_column(Text, nullable=False, default="issued",
                                        server_default="issued")  # pending|approved|rejected|issued
    visibility: Mapped[str] = mapped_column(Text, nullable=False, default="public",
                                            server_default="public")  # public|private
    source: Mapped[str] = mapped_column(Text, nullable=False, default="manual",
                                        server_default="manual")  # manual|ai|copilot
    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    issued_at: Mapped[datetime | None] = mapped_column(DateTime)
    from_user: Mapped[User] = relationship(foreign_keys=[from_user_id])
    to_user: Mapped[User] = relationship(foreign_keys=[to_user_id])
    value: Mapped["CompanyValue"] = relationship()
    __table_args__ = (Index("awards_to_status_idx", "to_user_id", "status"),
                      Index("awards_status_idx", "status"))


class Feedback(Base):
    __tablename__ = "feedback"
    id: Mapped[uuid.UUID] = uuid_pk()
    from_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    to_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL"))
    type: Mapped[str] = mapped_column(Text, nullable=False)  # top_down|peer|upward|kudos
    ratings: Mapped[dict | None] = mapped_column(JSONB)       # {valueKey: 1..5}
    body: Mapped[str | None] = mapped_column(Text)
    anonymous: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False,
                                            server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    from_user: Mapped[User] = relationship(foreign_keys=[from_user_id])
    to_user: Mapped[User] = relationship(foreign_keys=[to_user_id])
    __table_args__ = (Index("feedback_to_type_idx", "to_user_id", "type"),)


class FeedbackRequest(Base):
    __tablename__ = "feedback_requests"
    id: Mapped[uuid.UUID] = uuid_pk()
    cycle_label: Mapped[str] = mapped_column(Text, nullable=False)
    requester_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    target_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)  # upward|peer
    due_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending",
                                        server_default="pending")  # pending|submitted
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    requester: Mapped[User] = relationship(foreign_keys=[requester_id])
    target: Mapped[User] = relationship(foreign_keys=[target_id])
    __table_args__ = (Index("freq_target_status_idx", "target_id", "status"),)


FEEDBACK_TYPES = ["top_down", "peer", "upward", "kudos"]
VALUE_TIERS = ["standard", "leadership"]
AWARD_STATUSES = ["pending", "approved", "rejected", "issued"]
```

### Shared service `backend/app/services/recognition.py` (Foundation creates in full)

This is the single source of truth for response shapes + the approval rule + the anonymity mask. Every router imports from here.

```python
import uuid
from datetime import timedelta
from sqlalchemy import and_, select
from sqlalchemy.orm import Session
from app.core.rbac import can_manage
from app.db.models import BadgeAward, CompanyValue, Feedback, FeedbackRequest, User, utcnow


def value_out(v: CompanyValue) -> dict:
    return {"id": str(v.id), "key": v.key, "label": v.label, "icon": v.icon,
            "colorClass": v.color_class, "tier": v.tier, "active": v.active,
            "sortOrder": v.sort_order}


def award_out(a: BadgeAward) -> dict:
    return {"id": str(a.id), "fromUserId": str(a.from_user_id),
            "fromUserName": a.from_user.name, "toUserId": str(a.to_user_id),
            "toUserName": a.to_user.name, "valueId": str(a.value_id),
            "valueKey": a.value.key, "valueLabel": a.value.label,
            "valueIcon": a.value.icon, "valueColorClass": a.value.color_class,
            "note": a.note, "evidence": a.evidence, "status": a.status,
            "visibility": a.visibility, "source": a.source,
            "createdAt": a.created_at.isoformat(),
            "issuedAt": a.issued_at.isoformat() if a.issued_at else None}


def feedback_out(f: Feedback, viewer: User) -> dict:
    """Anonymity mask: an anonymous entry hides its author from everyone EXCEPT
    an admin (who can unmask for abuse/HR)."""
    unmasked = (not f.anonymous) or viewer.is_admin
    return {"id": str(f.id), "toUserId": str(f.to_user_id), "toUserName": f.to_user.name,
            "projectId": str(f.project_id) if f.project_id else None,
            "type": f.type, "ratings": f.ratings, "body": f.body,
            "anonymous": f.anonymous, "createdAt": f.created_at.isoformat(),
            "fromUserId": str(f.from_user_id) if unmasked else None,
            "fromUserName": f.from_user.name if unmasked else "Anonymous"}


def request_out(r: FeedbackRequest) -> dict:
    return {"id": str(r.id), "cycleLabel": r.cycle_label,
            "requesterId": str(r.requester_id), "requesterName": r.requester.name,
            "targetId": str(r.target_id), "targetName": r.target.name,
            "kind": r.kind, "dueDate": r.due_date.isoformat() if r.due_date else None,
            "status": r.status, "createdAt": r.created_at.isoformat()}


def award_needs_approval(db: Session, awarder: User, recipient_id: uuid.UUID,
                         value: CompanyValue) -> bool:
    """Auto-issue when the awarder manages the recipient (or is admin) AND the value
    is standard AND it isn't a repeat of the same awarder→recipient→value in 30 days.
    Otherwise the recipient's manager must approve."""
    if value.tier == "leadership":
        return True
    if not can_manage(db, awarder, recipient_id):
        return True
    since = utcnow() - timedelta(days=30)
    repeat = db.execute(select(BadgeAward.id).where(and_(
        BadgeAward.from_user_id == awarder.id, BadgeAward.to_user_id == recipient_id,
        BadgeAward.value_id == value.id, BadgeAward.created_at >= since))).first()
    return repeat is not None
```

### Pydantic request models (each router defines its own; shapes fixed here)

- `values.py` — `ValueIn{key,label,icon,colorClass,tier,sortOrder,active}`, `ValuePatch{label?,icon?,colorClass?,tier?,sortOrder?,active?}`
- `badges.py` — `AwardIn{toUserId:uuid, valueId:uuid, note?:str, visibility:str='public'}`, `AwardDecision{approve:bool}`
- `feedback.py` — `FeedbackIn{toUserId:uuid, projectId?:uuid, type:str, ratings?:dict, body?:str, anonymous:bool=False}`, `RequestIn{targetId:uuid, kind:str, cycleLabel:str, dueDate?:date}`, `RequestPatch{status:str}`

### API surface (exact paths — frontend action files call these)

| Method & path | Who | Returns |
|---|---|---|
| `GET /api/values?active=` | any | `[value_out]` |
| `POST /api/values` / `PATCH /api/values/{id}` / `DELETE /api/values/{id}` | admin | `{id}` / `{ok}` |
| `POST /api/awards` `AwardIn` | any (RBAC in service) | `award_out` (status issued or pending) |
| `GET /api/awards?toUserId=&status=` | any (scoped: public issued, or party to it) | `[award_out]` |
| `GET /api/awards/pending` | manager | awards awaiting MY approval (`to_user`'s manager == me) |
| `POST /api/awards/{id}/decision` `AwardDecision` | recipient's manager / admin | `{ok}` |
| `GET /api/leaderboard?scope=org` | any | `[{userId,userName,count,byValue:{key:count}}]` (issued public only) |
| `POST /api/feedback` `FeedbackIn` | any | `feedback_out(viewer)` |
| `GET /api/feedback?toUserId=&type=&box=received\|given` | scoped | `[feedback_out(viewer)]` |
| `GET /api/feedback/{id}/author` | admin only | `{fromUserId, fromUserName}` (unmask) |
| `POST /api/feedback/requests` `RequestIn` / `GET /api/feedback/requests?box=` / `PATCH .../{id}` | scoped | `request_out` |
| `GET /api/badge-suggestions` | manager | pending `badge_suggestion` proposals (4C; reuses aiProposals) |

### Frontend `types.ts` (Foundation appends)

```ts
export type ApiValue = { id:string; key:string; label:string; icon:string; colorClass:string; tier:string; active:boolean; sortOrder:number };
export type ApiAward = { id:string; fromUserId:string; fromUserName:string; toUserId:string; toUserName:string; valueId:string; valueKey:string; valueLabel:string; valueIcon:string; valueColorClass:string; note:string|null; evidence:{sourceType?:string;sourceId?:string;quote?:string}|null; status:string; visibility:string; source:string; createdAt:string; issuedAt:string|null };
export type ApiFeedback = { id:string; toUserId:string; toUserName:string; projectId:string|null; type:string; ratings:Record<string,number>|null; body:string|null; anonymous:boolean; createdAt:string; fromUserId:string|null; fromUserName:string };
export type ApiFeedbackRequest = { id:string; cycleLabel:string; requesterId:string; requesterName:string; targetId:string; targetName:string; kind:string; dueDate:string|null; status:string; createdAt:string };
export type ApiLeaderboardRow = { userId:string; userName:string; count:number; byValue:Record<string,number> };
```

### Nav (Foundation edits `layout.tsx`)

Add to the BASE nav (everyone): `{ href:"/recognition", label:"Recognition", icon:<Award className="h-4 w-4"/> }`, `{ href:"/feedback", label:"Feedback", icon:<MessageSquareHeart className="h-4 w-4"/> }`, `{ href:"/wall", label:"Wall", icon:<Sparkles className="h-4 w-4"/> }`. Import `Award`, `MessageSquareHeart` from lucide-react (Sparkles already imported). Admin gets a values link under the existing admin section is optional — values CRUD can live in the Recognition page for admins.

### Seed (`backend/app/db/seed.py` — Foundation appends a `seed_values()` called from `main()` after projects)

The 6 values: `customer_first`/Customer first/ti-heart/bdg-blue, `velocity`/Velocity/ti-rocket/bdg-teal, `ownership`/Ownership/ti-shield-check/bdg-purple, `people`/People/ti-users/bdg-coral, `be_bold`/Be bold/ti-bolt/bdg-amber (tier leadership), `community`/Community/ti-plant-2/bdg-green. All `active=true`, sort_order 0..5. Idempotent (skip if any CompanyValue exists). Tests seed their own via a fixture, so also add a conftest helper `seed_values(db)` returning a {key: CompanyValue} dict.

---

## Task F — FOUNDATION (serial; must finish before any fan-out)

**Owns (only this task touches):** `models.py`, `main.py`, `types.ts`, `layout.tsx`, the new migration, `app/services/recognition.py`, `app/db/seed.py`, `backend/tests/conftest.py` (add `seed_values`), and creates EMPTY router stubs `app/api/values.py`, `app/api/badges.py`, `app/api/feedback.py` each containing only `from fastapi import APIRouter; router = APIRouter(prefix="/api", tags=["..."])` and registered in `main.py`. Also creates EMPTY frontend action files `frontend/src/app/recognition-actions.ts` and `frontend/src/app/feedback-actions.ts` with the real proxy functions (below) since their contracts are fixed.

**Steps:**
1. Append the 4 models + constants to `models.py` (exact code above).
2. Create `app/services/recognition.py` (exact code above).
3. Create the 3 router stubs and register all 3 in `main.py` (`include_router`).
4. Generate the migration on a fresh scratch container (port 5438), confirm `down_revision='016af15533ca'`, 4 tables + indexes, round-trip up/down. Apply to the test container too is not needed (conftest create_all builds them).
5. Append the TS types to `frontend/src/lib/types.ts`.
6. Add the 3 nav links + lucide imports to `layout.tsx`.
7. Add `seed_values()` to `seed.py` + a `seed_values(db)` fixture helper to `conftest.py`.
8. Write the recognition + feedback action proxy files (full): each exported action calls `api(path, {...})` and `revalidatePath`. Functions: `recognition-actions.ts` → `createAward`, `decideAward`, `createValue`, `updateValue`, `deleteValue`; `feedback-actions.ts` → `submitFeedback`, `requestFeedback`, `updateRequest`. (Exact JSON bodies per the request models above.)
9. Write a Foundation test `backend/tests/test_models_phase4.py` asserting the 4 tables + key columns exist and `award_needs_approval`/`feedback_out` behave (unit-level, using `org` + `seed_values`).
10. Run `cd backend && .venv/bin/pytest tests/test_models_phase4.py -v` (pass) and full `-m "not bedrock"` (161+ expected); `cd frontend && npx tsc --noEmit` (clean — types compile even though pages don't exist yet).
11. Commit `feat(phase4): foundation — models, recognition service, contracts, stubs, seed`.

Foundation returns a structured result: `{ok: true, migrationRev: "<id>", testCount: <n>}`.

---

## BACKEND FAN-OUT (parallel — each task owns DISJOINT files, imports the locked contract, writes its own tests, does NOT run pytest or git)

> Each backend fan-out agent: implement the router/service + a test file, validate with `cd backend && .venv/bin/python -c "import <module>"` (catches import/type errors), but DO NOT run pytest (parallel runs would race the shared test DB) and DO NOT git-commit. Return `{unit, files:[...], testFile, notes}`.

### Task B1 — Values CRUD (`app/api/values.py`)
GET `/values?active=` → `[value_out]` ordered by sort_order; POST/PATCH/DELETE admin-only (`require_admin`). Validate `tier in VALUE_TIERS`. Test `tests/test_values.py`: list seeded; admin creates/edits/deletes; non-admin 403.

### Task B2 — Awards + approval (`app/api/badges.py` + `app/services/badges.py`)
- `app/services/badges.py`: `create_award(db, awarder, to_user_id, value_id, note, visibility) -> BadgeAward` using `award_needs_approval`; if no approval → status=issued, issued_at=now; else status=pending. `decide_award(db, approver, award, approve)` — approver must be the recipient's direct manager OR admin (else 403 in router); sets issued/rejected. `leaderboard(db, scope)` → aggregate of issued+public awards grouped by to_user with byValue counts.
- `app/api/badges.py`: POST `/awards` (any caller; can't award yourself → 400; resolves value; calls create_award; audit `badge.award`); GET `/awards?toUserId=&status=` (scope: a caller sees issued+public awards to anyone, plus any award they're the giver/recipient/approver of; private awards only to giver+recipient+admin); GET `/awards/pending` (manager: awards with status=pending whose to_user's manager==me); POST `/awards/{id}/decision` (recipient's manager/admin; audit `badge.approve`/`badge.reject`); GET `/leaderboard?scope=org`.
- Test `tests/test_badges.py`: manager awards report standard → issued; peer awards non-managed → pending + appears in that recipient's manager's `/awards/pending`; manager decides → issued; leaderboard counts only issued+public; can't self-award; leadership-tier always pending; repeat-in-30d pending.

### Task B3 — Feedback + requests (`app/api/feedback.py`)
POST `/feedback` (type in FEEDBACK_TYPES; can't feedback yourself; `feedback_out(viewer)`); GET `/feedback?toUserId=&type=&box=received|given` (received = to_user==me OR I manage to_user; given = from_user==me; ALWAYS via feedback_out so anonymity masks); GET `/feedback/{id}/author` (admin-only unmask → {fromUserId,fromUserName}); POST `/feedback/requests`, GET `/feedback/requests?box=incoming|outgoing`, PATCH `/feedback/requests/{id}` (target sets submitted). Audit `feedback.submit`. Test `tests/test_feedback.py`: submit top_down/peer(anonymous)/upward; recipient sees anonymous as "Anonymous" with fromUserId null; admin GET /author unmasks; can't self-feedback; request cycle create→list→submit.

### Task B4 — Copilot `award_badge` tool (4C) (`app/agents/copilot_tools.py` + `copilot.py`)
Add `_award_badge(member_name, value_key, note, tool_context)` plain fn + `@tool` wrapper; resolves member via existing `_resolve_member`/`_resolve_any_user`, resolves value by key, calls `app.services.badges.create_award` (auto-issue or pending per rule), returns a confirmation string incl. whether it was issued or sent for approval. Add to `ALL_TOOLS`. Update `_summarize` in `copilot.py` for the new tool. Update the SYSTEM prompt to mention awarding recognition. Test `tests/test_copilot_award.py`: `_award_badge` as a manager issues a badge to a report; as a non-manager (saket) → pending or refusal; unknown value_key handled.

### Task B5 — AI-detected recognition (4C) (`app/agents/recognition_detect.py` + `app/api/assistant.py` branch + `app/services/ingest.py` hook)
- `recognition_detect.py`: `detect_recognitions(raw, member_names) -> list[DetectedKudos]` (Strands structured output; `DetectedKudos{memberName, valueKey, note, quote}`; conservative — only clear, praise-worthy moments). System prompt maps to the 6 value keys.
- In `ingest_transcript` (ingest.py), after the existing classify/route, for ANY classification also run detection and emit `aiProposals.kind='badge_suggestion'` with payload `{toMemberName, valueKey, note, evidenceQuote}` for each detected kudos (resolve member to user_id via match_user; skip unresolved).
- In `assistant.py` `_apply_approval`, add an `elif p.kind == "badge_suggestion":` branch that resolves the value by key and calls `app.services.badges.create_award(db, me, p.user_id, value.id, note, "public")` with `source="ai"`, evidence from the payload quote. Also surface badge_suggestion in the proposals list (it already flows through `list_proposals`). 
- Test `tests/test_badge_suggestion.py` (detection monkeypatched): an ingested standup with a praise moment yields a badge_suggestion proposal; approving it issues a BadgeAward with source=ai + evidence quote.

---

## FRONTEND FAN-OUT (parallel — disjoint pages/components, import locked types + the Foundation action files, no git)

> Each frontend agent: build its page/component(s), validate with `cd frontend && npx tsc --noEmit` is NOT safe to run in parallel (one tsconfig) — instead just write code carefully against the locked `types.ts` and action files; the Verify phase runs tsc+build. Return `{unit, files:[...]}`. Use existing `@/components/ui` (Card, PageHeader, EmptyState, StatusBadge, Avatar, Stat), the tabler `ti ti-*` icon classes for value icons (the prototype uses them), and the prototype's `bdg-*` color classes (add them to `globals.css` — F8 note below).

### Task FE0 — value badge CSS (`frontend/src/app/globals.css`)
Add the prototype's `.bdg`, `.bdg-blue/.bdg-teal/.bdg-purple/.bdg-coral/.bdg-amber/.bdg-green` classes (light+dark) from the prototype `<style>`. This file is touched ONLY by FE0. (All other frontend tasks depend on these classes existing but don't edit the file.)

### Task FE1 — Recognition page (`app/(app)/recognition/page.tsx` + `components/recognition/award-form.tsx`, `award-feed.tsx`, `leaderboard.tsx`, `my-approvals.tsx`)
Tabs/sections: **Give a badge** (member select from `/api/users`, value picker from `/api/values` with icon+color, note, public/private, → `createAward`); **Recent recognition** feed (`/api/awards`); **Leaderboard** (`/api/leaderboard`); **Pending my approval** (`/api/awards/pending` + `decideAward` approve/reject), shown to managers. Beautiful value-badge chips using `bdg-*` + `ti` icons.

### Task FE2 — Feedback page (`app/(app)/feedback/page.tsx` + `components/feedback/feedback-form.tsx`, `feedback-inbox.tsx`, `request-list.tsx`)
Give-feedback form (type chips top_down/peer/kudos/upward; recipient + project selects; 1–5 rating row per active value; body; anonymous toggle for peer/upward → `submitFeedback`); inbox (received/given via `/api/feedback?box=`); request cycles (`/api/feedback/requests` + `requestFeedback`/`updateRequest`). Mirror the prototype's rating UI.

### Task FE3 — Recognition wall (4C) (`app/(app)/wall/page.tsx` + `components/recognition/wall.tsx`)
A distinctive, motion-rich org-wide wall of recent **issued public** awards (`/api/awards`) + the value leaderboard with momentum. Use CSS animations/transitions (no new deps): staggered fade-in cards, a subtle gradient, value-colored badges, a "rising value this week" highlight. This is the showcase — push the design (use the frontend-design aesthetic: distinctive type, generous spacing, motion with purpose; avoid generic card grids).

### Task FE4 — Profile badges + feedback on member page (`app/(app)/team/[id]/page.tsx`)
Add a **badge strip** (issued public awards to this member via `/api/awards?toUserId=`) with per-value tally, and a **received-feedback summary** (manager-only or self, via `/api/feedback?toUserId=&box=received`), placed beside the existing Phase-3 private-notes panel. This is the ONLY task that edits `team/[id]/page.tsx`.

### Task FE5 — Copilot award chip (`frontend/src/components/copilot-chat.tsx`)
Extend the tool-call chip rendering to give `award_badge` a distinct look (an award icon). This is the ONLY task that edits `copilot-chat.tsx`. Tiny.

---

## VERIFY (serial)

### Task V1 — Extend the Saket privacy suite (`backend/tests/test_privacy_saket.py`)
Append Phase-4 gates: Saket sees public issued awards + leaderboard + wall data; Saket cannot see a PRIVATE award he's not party to; Saket cannot approve/decide awards (403) or see `/awards/pending` for others; anonymous feedback about Saket shows author as "Anonymous" to Saket and to his manager, but an admin GET `/feedback/{id}/author` unmasks; Saket can't unmask (`/feedback/{id}/author` → 403 for non-admin); Saket can't award himself; Saket can't CRUD values (admin-only). Run the whole suite; if any fail → it's a real scoping bug, fix the responsible router.

### Task V2 — Full backend verification + fix loop
Run `cd backend && .venv/bin/pytest -q -m "not bedrock"`. Fix every failure (import errors, contract mismatches, RBAC). Re-run until green. Report the count.

### Task V3 — Frontend typecheck + build + fix loop
`cd frontend && npx tsc --noEmit && npm run build`. Fix every error against the locked types. Re-run until clean.

### Task V4 — Adversarial review
A reviewer agent reads the whole Phase-4 diff vs `main`: contract consistency (every serializer field consumed by the frontend type; no drift), RBAC on every new route, the anonymity mask (admin-only unmask), the approval rule, no secrets, migration integrity. Returns Critical/Important/Minor findings. The controller fixes Criticals/Importants, then commits per-slice.

---

## Commit plan (controller does these after the workflow, from the gathered changes)
`feat(phase4): foundation …` (F) → `feat(phase4): core recognition — values, awards, approval, leaderboard, UI` (B1,B2,FE0,FE1,FE4) → `feat(phase4): feedback — peer/360/upward/kudos, requests, anonymity` (B3,FE2) → `feat(phase4): exception features — AI detection, copilot award, recognition wall` (B4,B5,FE3,FE5) → `test(phase4): Saket privacy gates + docs`. Then Docker e2e + Playwright + merge.

## Self-review (contracts)
- Every `*_out` field appears in the matching TS type (value/award/feedback/request/leaderboard) — verified field-by-field.
- The anonymity mask lives in ONE place (`feedback_out`) so no router can leak an author; the only unmask path is the admin-only `/feedback/{id}/author`.
- `award_needs_approval` is the single approval rule, used by both the awards router and the copilot tool — no divergence.
- Disjointness: F owns all shared files; each fan-out task owns files no other task edits (listed per task). `team/[id]/page.tsx`→FE4 only; `copilot_tools.py`/`copilot.py`→B4 only; `assistant.py`/`ingest.py`→B5 only; `globals.css`→FE0 only; `copilot-chat.tsx`→FE5 only.
