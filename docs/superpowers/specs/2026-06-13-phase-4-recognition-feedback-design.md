# Pulse Phase 4 — Recognition & Feedback — Design

**Date:** 2026-06-13
**Status:** Approved in design session (Siddhant)
**Scope:** Integrate the Klypup recognition prototype (`klypup_prototype_v2.html`) into Pulse: a company-values badge system, multi-source feedback (top-down / peer-360 / upward / kudos), a leaderboard and recognition wall, all on the existing org — plus three AI-native "exception" features that a bolt-on badge tool can't do.

**Builds on:** Phases 1–3 (merged to `main`). Reuses users, projects, subtree RBAC (`app/core/rbac.py`), the audit log, the AI proposal approve/reject machinery (`app/api/assistant.py` `_apply_approval`), the Phase-2 meeting ingest pipeline (`app/services/ingest.py`), and the Phase-3 copilot (`app/agents/copilot.py` + `copilot_tools.py`).

---

## 1. Context

The prototype is a recognition + feedback layer for the *same* org and people Pulse already manages (Hari Om/DevOps, Saket·Siddhant·Shivam/AI, Paras/Fullstack). It has four surfaces — **Projects** (teams with a health score, members with allocation + earned badges), **Feedback inbox** (top-down / peer / kudos / upward requests), **Give feedback** (typed form, 1–5 rating across 6 values, anonymous for peer), and **Badges** (award a value-badge with a note, optional HR approval, then notify → show on profile → leaderboard).

The 6 Klypup values: **Customer first** (heart), **Velocity** (rocket), **Ownership** (shield-check), **People** (users), **Be bold** (bolt), **Community** (plant), each with the prototype's icon + color.

### Decisions locked (design session)

| Question | Decision |
|---|---|
| Feedback scope | **Full prototype**: recognition + peer/360 + top-down + upward cycles + leaderboard + team health |
| Exception feature | **All three**: AI-detected recognition, copilot `award_badge` tool, motion-rich recognition wall — sequenced |
| Approval | **Recipient's up-chain manager approves** (reuse org chart; no HR role). Auto-issue when awarder manages recipient or is admin |
| Values | **Admin-editable catalog now** (seeded with the 6) |
| Anonymous feedback | Hidden from recipient + managers; **admins can unmask** (abuse/HR). `from_user_id` always stored, exposed only to admins |
| Defaults | Awards **public by default** (private opt-in); team health = derived blend, tunable later |
| Process | Full spec (all 3 slices) → review → plan + build **slice 4A** subagent-driven → 4B → 4C |

### What reuses vs. what's new

| Reused as-is | New in Phase 4 |
|---|---|
| `users`, `projects`, subtree RBAC, audit log | `values`, `badge_awards`, `feedback`, `feedback_requests` tables |
| AI proposal approve/reject (`aiProposals` + `_apply_approval`) | proposal kind `badge_suggestion`; award/approval endpoints |
| Phase-2 `ingest_transcript` (classify→route→embed) | a recognition-detection step in the pipeline |
| Phase-3 copilot tools + chat | an `award_badge` copilot tool |
| Member pages, nav, `api()` proxy, action pattern | Recognition + Feedback tabs, leaderboard, recognition wall, profile badge strip |

---

## 2. Data model

All tables use the existing `uuid_pk()` + `utcnow` helpers. Alembic migration chains from the Phase-3 head `016af15533ca`.

| Table | Shape (essentials) | Purpose |
|---|---|---|
| `values` | `key` (unique), `label`, `icon`, `color_class`, `tier` (`standard`\|`leadership`), `active`, `sort_order` | admin-editable catalog; seeded with the 6 |
| `badge_awards` | `from_user_id`, `to_user_id`, `value_id`, `note`, `evidence` jsonb (`{sourceType, sourceId, quote}`), `status` (`pending`\|`approved`\|`rejected`\|`issued`), `visibility` (`public`\|`private`), `source` (`manual`\|`ai`\|`copilot`), `approved_by_id`, `issued_at` | a recognition award |
| `feedback` | `from_user_id` (NOT NULL, always stored), `to_user_id`, `project_id`, `type` (`top_down`\|`peer`\|`upward`\|`kudos`), `ratings` jsonb (`{valueKey: 1..5}`), `body`, `anonymous` bool | a feedback entry |
| `feedback_requests` | `cycle_label`, `requester_id`, `target_id`, `kind` (`upward`\|`peer`), `due_date`, `status` (`pending`\|`submitted`) | a requested feedback cycle |

Indexes: `badge_awards(to_user_id, status)`, `badge_awards(status)`, `feedback(to_user_id, type)`, `feedback_requests(target_id, status)`.

`evidence` on a badge_award links to the standup/transcript that justified an AI/copilot award (a chunk or transcript id + the quote), so the recognition is grounded and clickable.

---

## 3. Surfaces (frontend) & how they map

1. **Recognition tab** (new): give a badge (member + value picker + note + public/private), the recent-awards feed, the value leaderboard, and *your pending approvals* (awards to your reports awaiting your OK). The value picker uses the catalog's icons/colors.
2. **Feedback tab** (new): inbox (received / given / requests) + give-feedback form (type, 1–5 ratings across active values, anonymous toggle for peer/upward) + your open upward/peer request cycles.
3. **Member page** (`team/[id]`, existing): a **badge strip** + per-value tally + received feedback summary, beside the Phase-3 private-notes panel. Recognition is public; private notes stay author-only — two clearly different surfaces on one page.
4. **Projects / dashboard**: a per-team **health score** (derived) and badge counts. Reuses the projects the app already has.
5. **Recognition wall** (4C, new): a motion-rich org-wide wall of recent public awards + a leaderboard with momentum (streaks, rising values, team-vs-team).

---

## 4. Approval flow (reuses the org chart)

An award **A → B** with value `V`:
- **Auto-issued** (`status=issued`) when A manages B (subtree) or A is admin, AND `V.tier == standard`, AND it isn't a repeat of the same A→B→V within 30 days.
- **Pending → B's manager** (`status=pending`, routed to B's direct manager, or admin) when: A does not manage B (peer/cross-team), OR `V.tier == leadership`, OR it's a repeat within 30 days (anti-spam). The manager approves (`issued`) or rejects.
- Only `issued` + `public` awards count toward the leaderboard and appear on the wall. `private` awards are visible only to A and B.

Audit: every state change is logged (`badge.award`, `badge.approve`, `badge.reject`) — the note is allowed in audit detail (recognition is not secret), but anonymous-feedback authorship is never logged in a way non-admins can read.

---

## 5. The three exception features

1. **AI-detected recognition.** The Phase-2 ingest pipeline (and an on-demand scan over recent standups/transcripts) runs a recognition-detection agent that surfaces badge-worthy moments as `aiProposals.kind = 'badge_suggestion'`, payload `{toMemberName, valueKey, note, evidenceQuote, sourceRef}`. These appear in the Assistant approve flow; approving creates a `badge_award` with `source='ai'`, `evidence` populated, routed through the normal approval rule. Grounded in real meeting/standup evidence — the differentiator.
2. **Copilot `award_badge` tool.** A new RBAC-scoped tool on the Phase-3 copilot: "recognize Hari for the 2am pipeline save" → resolves the member, drafts a nomination note, creates the award (auto-issued or pending per the rule), and reports back as a tool-call chip. Also an AI "draft this note" affordance on the manual award form.
3. **Recognition wall + momentum.** A distinctive, motion-rich org-wide wall and value leaderboard (streaks, rising values, team momentum) built with the frontend-design / impeccable skills — the wow is in the UI/motion, grounded in real award data.

---

## 6. Privacy & visibility matrix (Phase 4 additions)

Enforced in the API/RBAC layer; every ❌ becomes a `test_privacy_saket.py` assertion.

| Data | Recipient | Their manager | Peers | Admin |
|---|---|---|---|---|
| A public issued badge award | ✅ | ✅ | ✅ (leaderboard/wall) | ✅ |
| A **private** badge award (A→B) | ✅ (B) | ❌ unless manager is A | ❌ | ❌ content; ✅ existence |
| **Anonymous** feedback author identity | ❌ | ❌ | ❌ | ✅ **admin can unmask** |
| Anonymous feedback text + ratings | ✅ (as "Anonymous") | aggregate only | ❌ | ✅ |
| Upward feedback (report→manager) author | ❌ to the manager | — | ❌ | ✅ |
| Pending award awaiting my approval | the approver (B's manager) sees it | — | ❌ | ✅ |

Hard rules:
1. No endpoint returns `feedback.from_user_id` for an anonymous entry **except** to an admin (a dedicated admin-only field/endpoint). The non-anonymous case attributes normally.
2. A private award is returned only to its giver and recipient (and admins see it exists, not necessarily its note in shared views).
3. The leaderboard/wall aggregate only `issued public` awards — a private award never leaks via a count.
4. The Saket suite asserts: Saket sees public awards + the wall; cannot see who gave anonymous feedback about him; cannot see private awards he's not party to; cannot approve/issue awards; an admin *can* unmask the anonymous author.

---

## 7. Slices (each ships and is testable on its own)

| Slice | Contents | Exit criteria |
|---|---|---|
| **4A — Core recognition** | `values` catalog (+admin CRUD, seed 6), `badge_awards`, manual award flow, up-chain approval (auto-issue/pending/approve/reject), leaderboard aggregate, badge strip + tally on member pages, Recognition tab (give + feed + leaderboard + my approvals), audit, migration, Saket-suite gates | a manager awards a standard badge to a report (auto-issued); a peer award to someone they don't manage goes pending and the recipient's manager approves it; leaderboard shows issued public awards; Saket can't approve/issue |
| **4B — Feedback** | `feedback` + `feedback_requests`, give-feedback form (type, ratings, anonymous), inbox (received/given/requests), upward & peer request cycles, anonymity (admin-unmask), team-health derivation, Saket-suite anonymity gates | submit top-down + peer (anonymous) + upward feedback; recipient sees anonymous as "Anonymous"; admin can unmask; an upward cycle can be requested and submitted |
| **4C — Exception features** | `badge_suggestion` proposal kind + recognition-detection in the ingest/scan pipeline; copilot `award_badge` tool + AI note-draft; the motion-rich recognition wall + momentum leaderboard | a real standup/transcript yields a badge_suggestion with an evidence quote, approvable in the Assistant; "recognize X for Y" via copilot issues/queues an award; the wall renders live award data with motion |

**Testing:** pytest per slice with the Saket privacy suite as the hard gate; live-AI tests (`-m bedrock`) for 4C's detection + copilot tool; Playwright smoke for the new tabs; Docker e2e before each merge — the established rhythm.

---

## 8. Out of scope (this design) / future

- Real notifications/email for award/feedback events (in-app inbox first).
- Slack/Teams posting of public recognition.
- Performance-review cycles that *aggregate* feedback into the monthly review (the data is there; the workflow is later).
- Gamification beyond the leaderboard (points, redeemable rewards).
- The three org-wide list endpoints (dashboard recentAudit, `/api/audit`, transcript list) remain a standing fast-follow — subtree-scope them alongside this work since recognition adds more org-wide reads.
