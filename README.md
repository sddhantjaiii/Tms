# Pulse — Team Management for Klypup

A monolithic Next.js app that replaces the IT Team Performance Tracker spreadsheet. Deployed on Vercel, backed by Neon Postgres, signed in with Microsoft 365, with AI standup processing via AWS Bedrock (Claude).

## Backend (FastAPI)

The `backend/` directory contains a Python/FastAPI service that uses SQLAlchemy models and Alembic for database migrations.

**Fresh database** (tests, Docker, staging):
```bash
cd backend
.venv/bin/alembic upgrade head
```
This runs both migrations: the baseline (creates all 8 tables) and the pgvector extension.

**Existing Neon database** (tables already created by Drizzle — production):
```bash
cd backend
.venv/bin/alembic stamp d783a27e5e40   # mark baseline as already applied
.venv/bin/alembic upgrade head          # applies only the pgvector extension migration
```
Baseline revision ID: `d783a27e5e40`

---

## What it does

**Sign-in: email + password, admin-managed.** The superadmin creates accounts (and sets/resets passwords) in Admin → Users; everyone can change their own password on their profile. Microsoft 365 sign-in + Teams transcript auto-fetch can be switched on later just by filling the Entra env vars — no code changes.

**Role-based visibility through the org chart.** Every person has a manager. You see yourself plus everyone in your reporting subtree, recursively — a lead sees their reports, the CTO sees every lead and their teams, the CEO (top of chain) sees everyone. Admins see and manage everything. There are no hardcoded "CEO/CTO" roles to maintain — visibility is purely the manager chain, editable in Admin.

**Monthly Performance Tracker.** The live version of the Excel: per-member project, allocation, status, tasks planned vs completed, performance score, remarks. Auto-computed completion rates and totals, month navigation, one-click "start from last month", and `.xlsx` export in the original sheet's format.

**Tasks & deliverables.** Per-member task lists per month (the per-employee Excel tabs): status, % complete, dates, weekly updates, blockers, and manager comments.

**Daily standups.** Morning and evening entries per person per day (done / next / blockers), with a who's-posted dashboard view.

**AI Assistant (the standup automation).** Import a Teams meeting transcript — paste/upload (.vtt/.txt) today; direct fetch from Teams via Graph once Microsoft sign-in is enabled. Claude (via Bedrock) extracts per-person standup entries, task progress updates, and newly-mentioned tasks. Everything lands as **pending proposals** — a manager approves or rejects each one (or "approve all"). Only approved items touch real data, and every applied change is tagged `AI` in the activity log. There's also a one-click AI weekly digest for managers.

**Admin & audit.** Manage people, emails, manager chain (cycle-proof), projects, admin/active flags. Full activity log.

## Stack

Next.js 15 (App Router, server actions) · Neon Postgres + Drizzle ORM · Auth.js v5 with Microsoft Entra ID · AWS Bedrock via Vercel AI SDK · Tailwind CSS · Recharts. One repo, one deploy — no separate backend.

---

## Setup (≈30 minutes)

### 1. Neon (database)

1. Create a project at [neon.tech](https://neon.tech) → copy the **pooled** connection string.
2. Locally: `cp .env.example .env`, paste it as `DATABASE_URL`.
3. `npm install`
4. `npm run db:push` — creates the tables.
5. `npm run db:seed` — loads the team + June 2026 data from the Excel.

> Seeded teammate emails are guesses (`firstname.lastname@klypup.com`) and have **no passwords** — only the admin account can sign in at first. Set passwords (and fix emails) in **Admin → Users**.

### 2. Auth

Email + password, out of the box. `npm run db:seed` creates the admin (`siddhant.jaiswal@klypup.com`, password from `SEED_ADMIN_PASSWORD`, default `ChangeMe123!` — change it after first login). Generate `AUTH_SECRET` with `npx auth secret` or `openssl rand -base64 32`.

<details>
<summary><b>Optional, later: Microsoft 365 sign-in + Teams transcript auto-fetch</b></summary>

1. [Azure portal](https://portal.azure.com) → **Microsoft Entra ID → App registrations → New registration**.
   - Name: `Pulse`; account type: *single tenant*.
   - Redirect URI (Web): `https://YOUR-APP.vercel.app/api/auth/callback/microsoft-entra-id` (add `http://localhost:3000/api/auth/callback/microsoft-entra-id` for local dev).
2. **Certificates & secrets** → new client secret → copy the **value** → `AUTH_MICROSOFT_ENTRA_ID_SECRET`.
3. Overview page → copy **Application (client) ID** → `AUTH_MICROSOFT_ENTRA_ID_ID`, and **Directory (tenant) ID** → put into `AUTH_MICROSOFT_ENTRA_ID_ISSUER` (`https://login.microsoftonline.com/TENANT_ID/v2.0`).
4. **API permissions** → add *delegated* Microsoft Graph permissions:
   - `User.Read`, `Calendars.Read`, `OnlineMeetings.Read` — sign-in + listing meetings
   - `OnlineMeetingTranscript.Read.All` — reading Teams transcripts ⚠️ needs **Grant admin consent**
5. Fill the three `AUTH_MICROSOFT_ENTRA_ID_*` env vars — the "Continue with Microsoft" button and Teams auto-fetch appear automatically. Emails in Pulse must match M365 addresses.

> Transcript fetching uses the signed-in manager's own meeting access (organizer or attendee, and **transcription must be ON** during the meeting).
</details>

### 3. AWS Bedrock (AI)

1. AWS console → **Bedrock → Model access** → enable Anthropic Claude models in your region.
2. Pick ONE auth method:
   - **Bedrock API key (simplest):** Bedrock console → **API keys** → generate a long-term key → `AWS_BEARER_TOKEN_BEDROCK`.
   - **IAM:** access key with `bedrock:InvokeModel` → `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`. Already signed in with the AWS CLI? Run `aws configure export-credentials --format env` and copy the values into `.env`.
3. Set `AWS_REGION` and `BEDROCK_MODEL_ID` to a model you actually have access to (see `.env.example`; APAC regions use `apac.`-prefixed inference profiles).

### 4. Vercel (deploy)

1. Push this folder to a Git repo → **vercel.com → Import**.
2. Add every variable from `.env.example` in **Project → Settings → Environment Variables**.
3. Deploy. Then add the production redirect URI in Entra (step 2.1).
4. Sign in with your Microsoft account (`siddhant.jaiswal@klypup.com` is seeded as **admin**).

Local dev: `npm run dev` → http://localhost:3000.

---

## How RBAC maps to your ask

> "CEO can see everything, CTO can see AI lead data…"

Set it up in **Admin → Users → Reports to**: CEO has no manager; CTO reports to CEO; AI Lead reports to CTO; AI team reports to AI Lead. Then: CEO sees all, CTO sees AI Lead + AI team (+ anyone else under CTO), AI Lead sees their team, members see only themselves. The seed makes Siddhant top-of-chain and admin; rearrange as your real org grows.

## Daily AI flow

1. Run your morning/evening standup in Teams with transcription on.
2. Pulse → **AI Assistant** → *From Microsoft Teams* → pick the meeting → **Import & parse** (or paste the transcript).
3. Review the proposed standup entries / task updates → **Approve** (or fix assignment / reject).
4. Dashboard, standups, tasks and tracker all update — audit-logged with an `AI` tag.

## Notes & limits

- **Sessions** are JWT-based; role/manager changes apply on next sign-in (data visibility is enforced per-request server-side, so revoked users lose data access immediately via the `active` flag).
- **Graph API**: meeting → transcript resolution is done via the user's calendar; very old meetings or channel meetings may not resolve.
- The AI never writes directly to your data — proposals only, by design.
- `users.email` must equal the M365 sign-in email (case-insensitive).
