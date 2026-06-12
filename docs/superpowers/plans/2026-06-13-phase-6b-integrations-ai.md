# Phase 6B — Integrations & AI (parallel build)

> Workflow: Foundation → parallel backend + frontend → Verify. Fan-out never edits `models.py`/`main.py`/`config.py`/`types.ts`/`layout.tsx`, never runs git, runs pytest ONLY with `${TDB}` (`:5434`).

**Goal:** the integration + AI deferred items — brief **push delivery** (email/Teams), **AI review-cycle drafts** (roll a month's feedback + the manager's notes into a draft review), **Slack/Teams recognition posting**, and a read-only **MCP server**. No new tables (stateless services + env config). **Builds on** Phases 1-6A (`main`), 307 tests, alembic head `387b415dc383`. `mcp`/FastMCP is installed; agent keys (`agent_auth.verify_agent_key`) ship from 6A.

---

## CONTRACT (Foundation locks)

### Settings (`app/core/config.py`, all default "")
`SMTP_HOST, SMTP_PORT (int=587), SMTP_USER, SMTP_PASSWORD, SMTP_FROM, TEAMS_WEBHOOK_URL, SLACK_WEBHOOK_URL`. Helper `notify_status()` (a property/dict) → `{email: bool(SMTP_HOST and SMTP_FROM), teams: bool(TEAMS_WEBHOOK_URL), slack: bool(SLACK_WEBHOOK_URL)}`.

### `app/services/notify.py` (Foundation writes FULL — small, shared)
```python
def send_email(to: str, subject: str, body: str) -> bool:
    # no-op (return False) if SMTP_HOST/SMTP_FROM unset; else smtplib.SMTP(host,port) starttls, login if user, sendmail. Swallow errors -> False.
def post_webhook(url: str, text: str) -> bool:
    # no-op if not url; else httpx.post(url, json={"text": text}) (Slack/Teams both accept {text}); errors -> False.
def post_recognition(award_summary: str) -> None:
    # post to TEAMS_WEBHOOK_URL and SLACK_WEBHOOK_URL if configured (best-effort).
def status() -> dict:  # mirrors settings.notify_status()
```
conftest sets the notify env vars empty (already empty by default) so all are no-ops in tests.

### Router stubs (Foundation registers): `app/api/review_draft.py`, `app/api/notify.py`.
### API surface
| Method & path | Who | |
|---|---|---|
| `POST /api/reviews/draft?userId=&month=` | manager-of user | `{remarks, suggestedScore, rationale, evidence:[{entity,entityId,label}]}` |
| `GET /api/notify/status` | any | `{email,teams,slack}` (booleans only — never secrets) |
| `POST /api/notify/test` | admin | sends a test email (to the admin) + test webhook; `{email:bool, teams:bool, slack:bool}` |

### TS (`types.ts`)
```ts
export type ApiReviewDraft = { remarks:string; suggestedScore:number|null; rationale:string; evidence:{entity:string;entityId:string;label:string}[] };
export type ApiNotifyStatus = { email:boolean; teams:boolean; slack:boolean };
```
### Actions (`frontend/src/app/insights-actions.ts` — extend): `draftReview(formData)` POST /api/reviews/draft; `testNotify()` POST /api/notify/test.

---

## Task F — FOUNDATION (serial)
Settings + `notify_status`; `app/services/notify.py` (full); router stubs registered; TS types; extend insights-actions.ts; conftest leaves notify env empty. NO migration (no schema change) — skip the migration step. Test `tests/test_notify.py`: `notify.status()` all-false when unset; `send_email`/`post_webhook` return False (no-op) when unset (monkeypatch nothing — they just no-op). Run pytest on :5434 (ignore the known :5433 wiring test), tsc clean. Return `{ok, testCount}` (migrationRev "none").

## BACKEND FAN-OUT (parallel; disjoint; :5434; no git)
- **B1 review-draft** — `app/agents/review_draft.py`: `draft_review(context_md) -> ReviewDraft{remarks:str, suggestedScore:float|None, rationale:str}` (Strands structured; suggest a 1-5 score only with enough evidence, else null; cite specifics). `app/api/review_draft.py`: POST `/api/reviews/draft?userId=&month=` (require can_manage(me,userId)); gather that month's feedback to the user (`feedback`), the manager's OWN private notes about them (`visible_notes_about(db, me, userId)` filtered author==me), tasks + the existing review; build context_md; call draft_review; return `{remarks, suggestedScore, rationale, evidence:[{entity,entityId,label} for the gathered items]}` (NOT persisted — the manager edits the real review). Tests `tests/test_review_draft.py` (monkeypatch draft_review): returns a draft for a managed user; 403 for a non-managed/peer; a foreign manager's note never enters the draft context (only me-authored). Owns ONLY: `app/agents/review_draft.py`, `app/api/review_draft.py`, `tests/test_review_draft.py`.
- **B2 notifications wiring** — (a) brief push: in `app/scheduler/jobs.py` morning_briefs/evening_briefs, after generating each brief, if `notify.status()["email"]` and the recipient has an email, `notify.send_email(recipient.email, "Your Pulse brief", brief.content_md)`. (b) recognition posting: in `app/api/badges.py`, when an award becomes issued+public (in the create path when status=='issued', AND in decide() when approve makes it issued), call `notify.post_recognition(f"{from} recognized {to} — {value} 🎉")`. (c) `app/api/notify.py`: GET /notify/status -> notify.status(); POST /notify/test (require_admin) -> send a test email to me.email + test webhooks, return the per-channel bool. Tests `tests/test_notify_wiring.py` (monkeypatch notify.send_email/post_recognition to record calls): issuing a public award calls post_recognition; a private award does NOT; /notify/test admin-only. Owns ONLY: `app/scheduler/jobs.py`, `app/api/badges.py`, `app/api/notify.py`, `tests/test_notify_wiring.py`.
- **B3 MCP server** — `app/mcp_server.py`: a FastMCP server (`from mcp.server.fastmcp import FastMCP`) exposing READ-ONLY tools scoped by an agent key passed as an env/arg (`PULSE_AGENT_KEY`) resolved via `app.services.agent_auth.verify_agent_key` to a user, then scoped by `visible_user_ids`: `team_status()` (subtree reviews/blockers, reuse copilot_tools `_team_snapshot`-style logic via a fresh SessionLocal), `search_transcripts(query)` (reuse `search_chunks` over the user's visible transcripts), `recent_standups(days)`. Each opens a SessionLocal, resolves the key→user, runs scoped, closes. A `if __name__ == "__main__": mcp.run()` entrypoint. Guard the FastMCP import so the module imports even if mcp were absent (it's present). Tests `tests/test_mcp.py`: the underlying scoped functions (call them directly with a db+user, NOT via the MCP transport) return subtree-scoped data; an invalid key → no user. Owns ONLY: `app/mcp_server.py`, `tests/test_mcp.py`.

## FRONTEND FAN-OUT (parallel; disjoint; no git)
- **FE1 review-draft + notify status** — (a) member page `frontend/src/app/(app)/team/[id]/page.tsx`: add a "Draft with AI" button to the monthly-review form (manager-only) that calls `draftReview` and pre-fills the remarks textarea + score input (a small client component `components/review-draft-button.tsx` that fetches the draft and fills the form fields, or shows the draft for copy). (b) integrations page `frontend/src/app/(app)/integrations/page.tsx`: a "Notifications" card showing `/api/notify/status` (email/Teams/Slack configured?) with a "Send test" button (admin) calling testNotify. Owns ONLY: team/[id]/page.tsx, integrations/page.tsx, components/review-draft-button.tsx. (Note: 6A's FE3 also edited integrations/page.tsx — but that's MERGED to main now, so this edits the current file; single-owner this phase.)

## VERIFY (serial)
- **V1 Saket gates** — append: Saket can't draft a review for anyone (not a manager → 403); a review draft for a managed user never includes a foreign manager's private note (only me-authored); /notify/test is admin-only; recognition posting only fires for issued+public. Whole privacy suite green (:5434).
- **V2 backend green** (:5434, ignore the known wiring test). **V3 tsc+build.** **V4 review** (no secrets in /notify/status; review-draft note privacy = only me-authored; recognition posting gated to public+issued; MCP scoping by agent key + subtree; email/webhook no-op when unconfigured).

## Self-review
notify.* are env-gated no-ops (safe by default — nothing sends until configured). Review draft is NOT persisted (manager edits the real review) and includes only the manager's own notes. Recognition posting fires only on issued+public. MCP tools are read-only + agent-key-scoped + subtree-filtered. /notify/status returns booleans only. Disjoint ownership: B1 review_draft files; B2 jobs+badges+notify api; B3 mcp; FE1 member+integrations pages.
