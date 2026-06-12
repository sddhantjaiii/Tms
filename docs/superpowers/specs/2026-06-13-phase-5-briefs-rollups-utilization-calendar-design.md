# Pulse Phase 5 — Briefs, Rollups, Utilization & Calendar — Design

**Date:** 2026-06-13
**Status:** Approved direction (Siddhant: "complete everything")
**Scope:** The four things still missing from the original brainstorm: a **role-aware AI briefing / smart dashboard** (replacing the laptop-time greeting), **hierarchical standup rollups** (group standup → the manager's 1:1 → the CEO brief), **automatic/derived utilization** (kills the manual 100%), and a **Teams-style calendar UI** (month/week grid, expandable days). Phase 6 will take the remaining deferred + optional items.

**Builds on:** Phases 1-4 (merged). Reuses users/projects/RBAC/audit/standups/tasks/reviews/meetings/copilot/private-notes, the APScheduler in `app/scheduler/`, the existing weekly digest (upgraded into the brief generator), and the established serializer + locked-contract build pattern.

---

## 1. AI Briefings / Smart Dashboard

**Today:** the dashboard opens with `Good morning, {name}` and offers a manual, weekly, manager-only plain-text digest. **Target:** the hero becomes a role-aware brief, generated morning + evening, cached per person, refreshable on demand, every line citing its source row.

- **Table `briefs`** — `{recipient_id, brief_date, kind (morning|evening), content_md, source_refs jsonb ([{entity, entityId, label}]), generated_at}`, unique `(recipient_id, brief_date, kind)`.
- **Generator** — one function parameterized by the recipient's subtree (`visible_user_ids`). Anatomy (the market-converged shape): **changed since last brief · what's blocked · people to talk to · metric deltas · top 3 today**. Priti gets org-wide; Satish his subtree; Siddhant his team; Saket his own day. Consumes standups, tasks, reviews, approved **rollups** (§2), **utilization signals** (§3), and the recipient's own **private notes** (Phase 3 `visible_notes_about` — author-only; never another person's notes).
- **People-flags** (derived, surfaced ONLY in the direct manager's brief, framed as "worth a 1:1," never a score): recurring blocker (same blocker text across ≥3 standups), velocity drop (task %-complete delta vs the person's 3-month norm), silent member (no standup ≥M working days).
- **Delivery:** scheduled (APScheduler ~08:00 + ~18:00 in `APP_TIMEZONE`) generates+caches for every active user; an on-demand **Refresh** regenerates the caller's current brief. In-app only this phase (email/Teams push is Phase 6).
- **Dashboard:** replace the greeting hero with the cached brief — markdown render + a **Refresh** button + **drill-down** (each cited bullet links to its source row: a task, a standup, a review, a meeting). Keep the existing stats/charts/today-standups below.

## 2. Hierarchical standup rollups

The differentiated feature: the group standup (Siddhant + Shivam + Saket) auto-drafts Siddhant's "team" section for the evening 1:1 with Satish, which then flows up into Priti's brief.

- **Table `rollups`** — `{manager_id, roll_date, kind (evening default), summary_md, source_standup_ids jsonb, status (draft|approved), approved_at}`, unique `(manager_id, roll_date, kind)`.
- **Rollup agent** (scheduled before the evening 1:1, and on-demand) — walks the manager's subtree, summarizes that day's `standups` rows into "your team's day" with **source-linked citations** (each section cites the standup ids it came from). Lands as `draft`.
- **Approval** — the manager reviews/edits and approves before the rollup is visible up-chain or used in any upward brief (reuses the approve-before-it-flows-up posture; only `approved` rollups feed §1's brief for the manager's manager).
- **Blocker → talking point** — a blocker in a standup (or `tasks.status='Blocked'`) auto-inserts a Phase-3 `talking_point` for the manager's next 1:1 (`source_type='blocker'`, `source_id`), so blockers become agenda items, not just labels.

## 3. Derived / automatic utilization

Kills the original complaint ("manual showing 100%").

- **Table `utilization_signals`** — `{user_id, signal_date, project_id, effort_pct, rationale, source_standup_id}`.
- **Nightly analyzer** (APScheduler) — per active user, reads the day's standups + task updates and produces an **effort split per project** (sums to ~100) + a one-line rationale, AI-derived. No new data entry.
- **Derived allocation** — the tracker + dashboard show a **derived %** = aggregate of the month's signals, with trend colors (≤85 green · 86-100 amber · >100 red · <70 under-allocated). The manual `users.allocation_pct` / `monthly_reviews.allocation_pct` become an explicit, visibly-marked **override** (`allocation_manual` bool); derived shows next to it.
- On-demand "recompute" for a member, plus the nightly pass.

## 4. Teams-style calendar UI

Replace the current simple meeting list at `/calendar` with a real calendar.

- **Month grid (default)** + **week view** toggle, month/week navigation. Each day cell shows its meetings as chips (classification-colored); a busy day shows "+N more."
- **Expand a day** → a day panel lists that day's meetings with classification badge + transcript status; **click a meeting** → detail (subject, time, attendees, AI summary, proposal count, transcript link).
- The manual **paste/import** moves into a side panel / modal ("Add a meeting" / "Import transcript") so it's available without dominating the view.
- Data: reuse `GET /api/meetings?from=&to=` (already supports the range); add a thin `GET /api/calendar?month=` that returns meetings grouped by day for the grid, or group client-side. Meeting detail reuses `GET /api/meetings/{id}`.

---

## Reuse & new tables summary

| Reused | New tables |
|---|---|
| users/projects/RBAC/audit/standups/tasks/reviews/meetings | `briefs`, `rollups`, `utilization_signals` |
| `app/scheduler/` (APScheduler) — add brief/rollup/utilization jobs | + `monthly_reviews.allocation_manual`, `users.allocation_manual` columns |
| Phase-3 `talking_points` (blocker→talking-point), `visible_notes_about` | |
| The weekly digest → upgraded into the brief generator | |
| `GET /api/meetings` (calendar grid) | optional `GET /api/calendar?month=` grouping endpoint |

## Privacy (Saket gates extend)

- A brief is per-recipient, subtree-scoped; Saket's brief = his own day only; he can't fetch anyone else's brief.
- People-flags appear only in the **direct manager's** brief.
- Rollups are visible to their owner; only **approved** rollups feed the up-chain brief; Saket can't read a manager's rollup.
- **Private notes never enter a brief except the author's own** (Phase-3 rule, already enforced by `visible_notes_about`).
- Utilization signals are subtree-scoped reads.

## Slices (one workflow, foundation-then-fanout)

| Slice | Contents |
|---|---|
| **Foundation** | 3 tables + 2 columns + migration; shared serializers + the brief/rollup/utilization service skeletons; TS types; router stubs; nav; conftest helpers |
| **5A utilization** | `utilization_signals`, nightly analyzer agent, derived-allocation service, tracker/dashboard derived %, manual-override flag |
| **5B rollups** | `rollups`, rollup agent, approve endpoint + UI, blocker→talking-point |
| **5C briefs / smart dashboard** | `briefs`, brief generator (consumes rollups+utilization+signals+notes), scheduled + on-demand, dashboard hero + drill-down, people-flags |
| **5D calendar UI** | month/week grid, expandable days, meeting detail, import modal |
| **Verify** | Saket gates, full pytest, tsc/build, **Playwright across every page/component**, live-AI checks for the 3 agents |

## Out of scope → Phase 6
Email/Teams push of briefs; perf-review cycles aggregating feedback+notes into the monthly review; subtree-scope the 3 org-wide list endpoints; unify the old Assistant paste path into the meeting pipeline; mood pulse; planned-vs-actual hours; OKRs/goals; MCP server; agent-filed standups; Slack/Teams recognition posting.
