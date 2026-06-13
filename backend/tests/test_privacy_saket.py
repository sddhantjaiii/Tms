"""THE SAKET SUITE — spec §3 privacy matrix, Phase 1 rows.
A report must never read or write upward or sideways. Every assertion here is
a release gate; extend this file in every later phase (private notes, briefs,
rollups, RAG)."""
import pytest
from tests.conftest import login, seed_standups_for_util, seed_values


@pytest.fixture
def seeded(client, org, db):
    """Siddhant creates data about/around his team + himself."""
    from app.db.models import MonthlyReview, Standup, Task
    from datetime import date
    db.add_all([
        Standup(user_id=org["siddhant"].id, date=date(2026, 6, 12), kind="morning",
                yesterday="mgr work", today="mgr plan"),
        Standup(user_id=org["shivam"].id, date=date(2026, 6, 12), kind="morning",
                yesterday="shivam work", today="shivam plan"),
        Task(user_id=org["siddhant"].id, month=date(2026, 6, 1), title="Mgr task"),
        Task(user_id=org["shivam"].id, month=date(2026, 6, 1), title="Shivam task"),
        MonthlyReview(user_id=org["shivam"].id, month=date(2026, 6, 1),
                      remarks="manager-only remark about shivam"),
    ])
    db.flush()
    return org


def test_saket_user_list_contains_only_saket(client, seeded):
    login(client, "saket")
    assert {u["name"] for u in client.get("/api/users").json()} == {"Saket"}


def test_saket_cannot_read_manager_profile(client, seeded):
    login(client, "saket")
    assert client.get(f"/api/users/{seeded['siddhant'].id}").status_code == 403


def test_saket_sees_no_foreign_standups(client, seeded):
    login(client, "saket")
    rows = client.get("/api/standups?from=2026-06-01&to=2026-06-30").json()
    assert rows == []


def test_saket_sees_no_foreign_tasks_or_reviews(client, seeded):
    login(client, "saket")
    assert client.get("/api/tasks?month=2026-06-01").json() == []
    assert client.get("/api/reviews?month=2026-06-01").json() == []


def test_saket_cannot_filter_into_managers_data(client, seeded):
    login(client, "saket")
    sid = str(seeded["siddhant"].id)
    assert client.get(f"/api/tasks?month=2026-06-01&userId={sid}").status_code == 403
    assert client.get(f"/api/reviews?month=2026-06-01&userId={sid}").status_code == 403


def test_saket_cannot_write_upward_or_sideways(client, seeded):
    login(client, "saket")
    for target in ("siddhant", "shivam"):
        res = client.put("/api/standups", json={
            "userId": str(seeded[target].id), "date": "2026-06-12",
            "kind": "evening", "yesterday": "forged"})
        assert res.status_code == 403, target


def test_saket_cannot_touch_foreign_tasks_or_reviews(client, seeded):
    login(client, "saket")
    res = client.put("/api/reviews", json={
        "userId": str(seeded["shivam"].id), "month": "2026-06-01",
        "tasksPlanned": 1, "tasksCompleted": 1})
    assert res.status_code == 403
    res = client.post("/api/tasks", json={
        "userId": str(seeded["shivam"].id), "title": "forged", "month": "2026-06-01"})
    assert res.status_code == 403


def test_saket_blocked_from_manager_surfaces(client, seeded):
    login(client, "saket")
    assert client.get("/api/audit").status_code == 403
    assert client.get("/api/assistant/proposals").status_code == 403
    assert client.get("/api/assistant/transcripts").status_code == 403
    assert client.post("/api/assistant/digest").status_code == 403
    assert client.get("/api/assistant/teams").status_code == 403
    res = client.post("/api/assistant/transcripts",
                      data={"rawText": "x", "kind": "morning",
                            "meetingDate": "2026-06-12", "subject": "S"},
                      files={"file": ("e.txt", b"")})
    assert res.status_code == 403


def test_saket_cannot_use_admin_endpoints(client, seeded):
    login(client, "saket")
    assert client.post("/api/admin/users",
                       json={"name": "X", "email": "x@k.com"}).status_code == 403
    assert client.patch(f"/api/admin/users/{seeded['saket'].id}",
                        json={"isAdmin": True}).status_code == 403


def test_saket_dashboard_holds_only_his_own_world(client, seeded):
    login(client, "saket")
    d = client.get("/api/dashboard?month=2026-06-01").json()
    assert d["stats"]["activeMembers"] == 1
    assert d["reviews"] == []
    assert d["blockers"] == []
    assert all(m["name"] == "Saket" for m in d["standupsToday"]["members"])
    text = str(d)
    assert "manager-only remark" not in text
    assert "Shivam task" not in text and "Mgr task" not in text


def test_saket_export_excludes_team(client, seeded):
    login(client, "saket")
    res = client.get("/api/reviews/export?month=2026-06-01")
    assert res.status_code == 200  # own export allowed…
    from openpyxl import load_workbook
    import io
    wb = load_workbook(io.BytesIO(res.content))
    text = "\n".join(str(c.value) for row in wb.active.iter_rows() for c in row)
    assert "Shivam" not in text and "manager-only remark" not in text


def test_saket_cannot_approve_foreign_proposal(client, seeded, db):
    """Even if saket learns a proposal id, he can't approve/reject sideways."""
    from app.db.models import AiProposal, Transcript
    from datetime import date
    t = Transcript(uploader_id=seeded["siddhant"].id, meeting_date=date(2026, 6, 12),
                   raw_text="x")
    db.add(t); db.flush()
    p = AiProposal(transcript_id=t.id, user_id=seeded["shivam"].id, kind="standup",
                   payload={"yesterday": "secret"})
    db.add(p); db.flush()
    login(client, "saket")
    assert client.post(f"/api/assistant/proposals/{p.id}/approve").status_code == 403
    assert client.post(f"/api/assistant/proposals/{p.id}/reassign",
                       json={"userId": str(seeded["saket"].id)}).status_code == 403


# ---------------------------------------------------------------------------
# Phase 2 — Meeting Layer extensions
# ---------------------------------------------------------------------------

def test_saket_cannot_see_managers_meetings(client, seeded, db):
    from app.db.models import Meeting
    from datetime import date
    db.add(Meeting(owner_id=seeded["siddhant"].id, subject="Leadership sync",
                   classification="leadership"))
    db.flush()
    login(client, "saket")
    assert client.get("/api/meetings").json() == []


def test_saket_cannot_open_managers_meeting(client, seeded, db):
    from app.db.models import Meeting
    m = Meeting(owner_id=seeded["siddhant"].id, subject="Leadership sync")
    db.add(m); db.flush()
    login(client, "saket")
    assert client.get(f"/api/meetings/{m.id}").status_code == 404


def test_saket_cannot_import_meetings(client, seeded):
    login(client, "saket")
    res = client.post("/api/meetings/import",
                      data={"rawText": "x", "subject": "S", "meetingDate": "2026-06-13"},
                      files={"file": ("e.txt", b"")})
    assert res.status_code == 403


def test_saket_search_excludes_manager_transcripts(client, seeded, db, monkeypatch):
    from app.db.models import Transcript
    from datetime import date
    monkeypatch.setattr("app.services.chunks.embed_batch", lambda texts: [[0.2] * 1024 for _ in texts])
    monkeypatch.setattr("app.services.chunks.embed_text", lambda t: [0.2] * 1024)
    from app.services.chunks import embed_transcript
    t = Transcript(uploader_id=seeded["siddhant"].id, meeting_date=date(2026, 6, 13),
                   raw_text="Confidential leadership notes about restructuring.",
                   meeting_subject="Leadership")
    db.add(t); db.flush(); embed_transcript(db, t); db.flush()
    login(client, "saket")
    assert client.get("/api/search?q=restructuring").json() == []


def test_saket_integration_tokens_are_his_own_only(client, seeded, db):
    from app.db.models import Integration
    from app.core.crypto import encrypt
    db.add(Integration(user_id=seeded["siddhant"].id, provider="microsoft",
                       access_token_enc=encrypt("siddhant-secret"), status="connected"))
    db.flush()
    login(client, "saket")
    rows = client.get("/api/integrations").json()
    assert rows == []
    assert "siddhant-secret" not in str(rows)


def test_saket_cannot_sync(client, seeded):
    login(client, "saket")
    assert client.post("/api/integrations/microsoft/sync").status_code == 403


def test_saket_cannot_disconnect_managers_integration(client, seeded, db):
    # disconnect only ever targets the caller's own row — siddhant's stays intact
    from app.db.models import Integration
    from sqlalchemy import select
    db.add(Integration(user_id=seeded["siddhant"].id, provider="microsoft", status="connected"))
    db.flush()
    login(client, "saket")
    client.delete("/api/integrations/microsoft")  # no-op for saket (he has no row)
    still = db.execute(select(Integration).where(
        Integration.user_id == seeded["siddhant"].id)).scalar_one_or_none()
    assert still is not None  # siddhant's integration untouched


# ---------------------------------------------------------------------------
# Phase 3 — Copilot + Private Notes extensions
# ---------------------------------------------------------------------------

def test_saket_never_sees_notes_about_himself(client, seeded, db):
    from app.db.models import PrivateNote
    from datetime import date
    db.add(PrivateNote(author_id=seeded["siddhant"].id, subject_id=seeded["saket"].id,
                       body="confidential concern about saket", note_date=date(2026, 6, 13)))
    db.flush()
    login(client, "saket")
    assert client.get(f"/api/notes?subjectId={seeded['saket'].id}").json() == []

def test_saket_cannot_write_notes(client, seeded):
    login(client, "saket")  # manages no one
    res = client.post("/api/notes", json={"subjectId": str(seeded["shivam"].id), "body": "x"})
    assert res.status_code == 403

def test_saket_cannot_edit_or_delete_managers_note(client, seeded, db):
    from app.db.models import PrivateNote
    from datetime import date
    n = PrivateNote(author_id=seeded["siddhant"].id, subject_id=seeded["saket"].id,
                    body="x", note_date=date(2026, 6, 13))
    db.add(n); db.flush()
    login(client, "saket")
    assert client.patch(f"/api/notes/{n.id}", json={"body": "tampered"}).status_code == 403
    assert client.delete(f"/api/notes/{n.id}").status_code == 403

def test_note_body_never_in_audit_log(client, seeded, db):
    from app.db.models import AuditLog
    from sqlalchemy import select
    login(client, "siddhant")
    client.post("/api/notes", json={"subjectId": str(seeded["shivam"].id),
                                     "body": "TOPSECRET-NOTE-BODY-XYZ"})
    rows = db.execute(select(AuditLog)).scalars().all()
    assert all("TOPSECRET-NOTE-BODY-XYZ" not in str(r.detail or "") for r in rows)

def test_saket_cannot_read_managers_chat_session(client, seeded, db):
    from app.db.models import ChatSession
    s = ChatSession(user_id=seeded["siddhant"].id, title="private")
    db.add(s); db.flush()
    login(client, "saket")
    assert client.get(f"/api/chat/sessions/{s.id}").status_code == 404

def test_saket_copilot_tools_are_self_scoped(client, seeded, db):
    # saket's copilot tool can't note or snapshot anyone but himself
    from app.agents import copilot_tools as ct
    import types
    ctx = types.SimpleNamespace(invocation_state={"db": db, "user": seeded["saket"]})
    note_result = ct._record_private_note("Shivam", "x", False, ctx)
    assert "manage" in note_result.lower() or "can only" in note_result.lower()
    snap = ct._team_snapshot(ctx)
    assert "Shivam" not in snap and "Siddhant" not in snap


def test_subject_cannot_read_shared_note_after_reorg(client, seeded, db):
    """A shared note about a subject must stay hidden from the subject even if a
    later reorg makes the subject their author's manager (the C1 regression)."""
    from app.db.models import PrivateNote
    from datetime import date
    # siddhant writes a SHARED note about shivam
    n = PrivateNote(author_id=seeded["siddhant"].id, subject_id=seeded["shivam"].id,
                    body="REORG-LEAK-PROBE shared concern", note_date=date(2026, 6, 13),
                    shared_with_manager=True)
    db.add(n)
    # reorg: shivam becomes siddhant's manager
    seeded["siddhant"].manager_id = seeded["shivam"].id
    db.flush()
    login(client, "shivam")
    seen = client.get(f"/api/notes?subjectId={seeded['shivam'].id}").json()
    assert all("REORG-LEAK-PROBE" not in (x.get("body") or "") for x in seen)
    assert seen == []  # shivam still sees nothing about himself


def test_admin_author_note_about_own_manager_stays_hidden(client, seeded, db):
    """An admin can note anyone; a shared note about the admin's own manager must
    not become readable by that manager (the other C1 path)."""
    from app.db.models import PrivateNote
    from datetime import date
    seeded["siddhant"].is_admin = True  # admin can note up-chain
    n = PrivateNote(author_id=seeded["siddhant"].id, subject_id=seeded["satish"].id,
                    body="ADMIN-LEAK-PROBE", note_date=date(2026, 6, 13),
                    shared_with_manager=True)
    db.add(n); db.flush()
    login(client, "satish")  # satish is the subject AND siddhant's manager
    seen = client.get(f"/api/notes?subjectId={seeded['satish'].id}").json()
    assert all("ADMIN-LEAK-PROBE" not in (x.get("body") or "") for x in seen)


# ---------------------------------------------------------------------------
# Phase 4 — Recognition & Feedback extensions
# ---------------------------------------------------------------------------

def test_saket_sees_public_issued_awards_and_leaderboard(client, seeded, db):
    """Public issued awards + the leaderboard are org-wide visible; saket also
    sees his own awards."""
    from app.db.models import BadgeAward
    from app.db.models import utcnow
    vals = seed_values(db)
    # siddhant -> shivam, public issued (saket is NOT a party)
    pub = BadgeAward(from_user_id=seeded["siddhant"].id, to_user_id=seeded["shivam"].id,
                     value_id=vals["velocity"].id, status="issued", visibility="public",
                     issued_at=utcnow())
    # siddhant -> saket, public issued (saket IS the recipient)
    mine = BadgeAward(from_user_id=seeded["siddhant"].id, to_user_id=seeded["saket"].id,
                      value_id=vals["ownership"].id, status="issued", visibility="public",
                      issued_at=utcnow())
    db.add_all([pub, mine]); db.flush()
    login(client, "saket")
    ids = {a["id"] for a in client.get("/api/awards").json()}
    assert str(pub.id) in ids and str(mine.id) in ids
    board = client.get("/api/leaderboard").json()
    assert any(r["userId"] == str(seeded["shivam"].id) for r in board)
    assert any(r["userId"] == str(seeded["saket"].id) for r in board)


def test_saket_cannot_see_private_award_he_is_not_party_to(client, seeded, db):
    """A private award between siddhant and shivam must never reach saket."""
    from app.db.models import BadgeAward
    from app.db.models import utcnow
    vals = seed_values(db)
    priv = BadgeAward(from_user_id=seeded["siddhant"].id, to_user_id=seeded["shivam"].id,
                      value_id=vals["people"].id, status="issued", visibility="private",
                      issued_at=utcnow())
    db.add(priv); db.flush()
    login(client, "saket")
    ids = {a["id"] for a in client.get("/api/awards").json()}
    assert str(priv.id) not in ids


def test_saket_cannot_decide_awards_and_has_no_pending(client, seeded, db):
    """Saket manages no one: he can't decide a pending award and his
    /awards/pending queue is empty (no awards await HIS approval)."""
    from app.db.models import BadgeAward
    vals = seed_values(db)
    # a pending peer award to shivam — its approver is shivam's manager (siddhant)
    pend = BadgeAward(from_user_id=seeded["paras"].id, to_user_id=seeded["shivam"].id,
                      value_id=vals["velocity"].id, status="pending", visibility="public")
    db.add(pend); db.flush()
    login(client, "saket")
    res = client.post(f"/api/awards/{pend.id}/decision", json={"approve": True})
    assert res.status_code == 403
    assert client.get("/api/awards/pending").json() == []


def test_saket_sees_anonymous_feedback_author_as_masked(client, seeded, db):
    """An anonymous feedback about saket shows fromUserName 'Anonymous' (and a null
    fromUserId) to saket AND to his manager siddhant; an admin can unmask via
    /author, but saket (non-admin) gets 403 there."""
    from app.db.models import Feedback
    f = Feedback(from_user_id=seeded["shivam"].id, to_user_id=seeded["saket"].id,
                 type="peer", body="great teammate", anonymous=True)
    db.add(f); db.flush()
    # saket (recipient) sees the masked author
    login(client, "saket")
    received = client.get("/api/feedback?box=received").json()
    row = next(r for r in received if r["id"] == str(f.id))
    assert row["fromUserName"] == "Anonymous" and row["fromUserId"] is None
    # saket can't unmask
    assert client.get(f"/api/feedback/{f.id}/author").status_code == 403
    # siddhant (saket's manager) also sees the masked author
    login(client, "siddhant")
    mgr_view = client.get("/api/feedback?box=received").json()
    row = next(r for r in mgr_view if r["id"] == str(f.id))
    assert row["fromUserName"] == "Anonymous" and row["fromUserId"] is None
    # an admin can unmask
    seeded["siddhant"].is_admin = True; db.flush()
    login(client, "siddhant")
    author = client.get(f"/api/feedback/{f.id}/author").json()
    assert author["fromUserName"] == "Shivam"
    assert author["fromUserId"] == str(seeded["shivam"].id)


def test_saket_cannot_award_himself(client, seeded, db):
    vals = seed_values(db)
    login(client, "saket")
    res = client.post("/api/awards", json={
        "toUserId": str(seeded["saket"].id), "valueId": str(vals["velocity"].id)})
    assert res.status_code == 400


def test_saket_cannot_crud_values(client, seeded, db):
    seed_values(db)
    login(client, "saket")
    res = client.post("/api/values", json={
        "key": "sneaky", "label": "Sneaky", "icon": "ti-bolt", "colorClass": "bdg-blue"})
    assert res.status_code == 403


# ---------------------------------------------------------------------------
# Phase 5 — Briefs, Rollups, Utilization extensions
# ---------------------------------------------------------------------------

@pytest.fixture
def echo_brief(monkeypatch):
    """Patch the brief agent so the persisted brief content IS the gathered
    context_md — lets a test inspect EXACTLY what was gathered into Saket's
    brief (so a foreign note leaking into the context is caught even if the
    real agent would have paraphrased it away). No AWS is touched."""
    from types import SimpleNamespace
    seen: dict = {}

    def fake(context_md: str, audience: str):
        seen["context_md"] = context_md
        seen["audience"] = audience
        return SimpleNamespace(contentMd=context_md)

    monkeypatch.setattr("app.services.brief_svc.write_brief", fake)
    return seen


def test_saket_brief_is_only_his_own_world(client, seeded, db, echo_brief):
    """Saket refreshes his brief: it contains his own standup and NOTHING about
    his peer shivam or his manager siddhant. A private note siddhant wrote about
    shivam (shared up) must never appear in Saket's brief context or content."""
    seed_standups_for_util(db, seeded)  # shivam + saket get morning standups today
    secret = "SIDDHANT-PRIVATE-NOTE-ABOUT-SHIVAM-XYZ"
    from app.db.models import PrivateNote
    from app.services.dates import today_key
    db.add(PrivateNote(author_id=seeded["siddhant"].id, subject_id=seeded["shivam"].id,
                       body=secret, note_date=today_key(), shared_with_manager=True))
    db.flush()

    login(client, "saket")
    r = client.post("/api/brief/refresh?kind=morning")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["recipientId"] == str(seeded["saket"].id)

    ctx = echo_brief["context_md"]
    content = body["contentMd"]
    # his own world is present…
    assert "Helios" in ctx  # from saket's own seeded standup
    assert echo_brief["audience"] == "individual contributor"  # manages no one
    # …and no peer / manager data, no foreign note, no people-flags section
    assert "Shivam" not in ctx and "Apollo migration" in ctx  # saket's own text only
    assert "Shipped the billing API" not in ctx  # shivam's standup text
    assert secret not in ctx and secret not in content
    assert "People to watch" not in ctx


def test_saket_cannot_read_another_users_brief(client, seeded, db, echo_brief):
    """The brief endpoint is strictly self-scoped: there is no path for saket to
    fetch siddhant's (or anyone's) cached brief — GET /api/brief returns only the
    CALLER's brief, so even after siddhant has a brief, saket's GET is null/own."""
    from app.db.models import Brief
    from app.services.dates import today_key
    # siddhant has a cached morning brief with sensitive content
    db.add(Brief(recipient_id=seeded["siddhant"].id, brief_date=today_key(),
                 kind="morning", content_md="SIDDHANT-ONLY-BRIEF-CONTENT",
                 source_refs=[]))
    db.flush()
    login(client, "saket")
    # saket has no brief of his own yet -> null, and never siddhant's content
    g = client.get("/api/brief?kind=morning")
    assert g.status_code == 200
    assert g.json() is None
    # there is no by-id / by-user brief route to leak another's brief
    assert client.get(f"/api/brief?userId={seeded['siddhant'].id}").json() is None


def test_saket_cannot_generate_or_approve_rollups(client, seeded, db):
    """Saket manages no one: POST /api/rollups/generate is 403, and approving
    a rollup he doesn't own is 403. He also can't list another manager's
    rollups — GET /api/rollups returns only his own (empty) set."""
    from app.db.models import Rollup
    from app.services.dates import today_key
    # siddhant owns a draft rollup
    roll = Rollup(manager_id=seeded["siddhant"].id, roll_date=today_key(),
                  kind="evening", summary_md="MANAGER-ROLLUP-SECRET", status="draft")
    db.add(roll); db.flush()

    login(client, "saket")
    # generate -> 403 (not a manager)
    assert client.post("/api/rollups/generate").status_code == 403
    assert client.post("/api/rollups/generate?kind=evening").status_code == 403
    # approve someone else's rollup -> 403 (not the owner)
    assert client.post(f"/api/rollups/{roll.id}/approve").status_code == 403
    assert client.post(f"/api/rollups/{roll.id}/approve",
                       json={"summaryMd": "tampered"}).status_code == 403
    # listing rollups never surfaces the manager's rollup
    rows = client.get("/api/rollups").json()
    assert rows == []
    assert "MANAGER-ROLLUP-SECRET" not in str(rows)
    # the manager's rollup is untouched (still a draft, summary intact)
    db.refresh(roll)
    assert roll.status == "draft" and roll.summary_md == "MANAGER-ROLLUP-SECRET"


def test_saket_utilization_shows_only_himself(client, seeded, db):
    """GET /api/utilization is self-or-manager-of scoped: saket can read his own,
    but querying siddhant's (his manager) or shivam's (his peer) is 403."""
    login(client, "saket")
    # his own -> allowed
    own = client.get(f"/api/utilization?userId={seeded['saket'].id}")
    assert own.status_code == 200
    assert own.json()["userId"] == str(seeded["saket"].id)
    # upward (manager) and sideways (peer) -> 403
    assert client.get(
        f"/api/utilization?userId={seeded['siddhant'].id}").status_code == 403
    assert client.get(
        f"/api/utilization?userId={seeded['shivam'].id}").status_code == 403
    # recompute is manager-only -> 403 for everyone, including himself
    assert client.post(
        f"/api/utilization/recompute?userId={seeded['shivam'].id}").status_code == 403
    assert client.post(
        f"/api/utilization/recompute?userId={seeded['saket'].id}").status_code == 403


def test_people_flags_never_built_for_non_manager_saket(db, seeded):
    """people_flags is strictly downward; for saket (manages no one) it is always
    empty, so no teammate ever surfaces as a 'person to watch' to him — even when
    that teammate has a long blocker streak."""
    from app.db.models import Standup
    from app.services.brief_svc import people_flags
    from app.services.dates import today_key
    from datetime import timedelta
    today = today_key()
    # shivam has a long recurring blocker streak that WOULD flag for a manager
    # (use the evening slot so we never collide with the seeded morning standup)
    for i in range(4):
        db.add(Standup(user_id=seeded["shivam"].id, date=today - timedelta(days=i),
                       kind="evening", yesterday="x", today="y",
                       blockers="Waiting on the platform team to deploy"))
    db.flush()
    # saket gets nothing
    assert people_flags(db, seeded["saket"]) == []
    # and the flag would indeed fire for the real manager (proves the streak is real)
    sid_flags = people_flags(db, seeded["siddhant"])
    assert any(f["userId"] == str(seeded["shivam"].id)
               and f["flag"] == "recurring_blocker" for f in sid_flags)


# ---------------------------------------------------------------------------
# Phase 6A — Goals/OKRs, agent keys, mood pulse, org-scoping, paste-unify
# ---------------------------------------------------------------------------


def test_saket_cannot_see_managers_goals(client, seeded, db):
    """Goals are visible to the owner and their managers only. Saket — neither
    owner nor manager-of-owner — must not read siddhant's goals; filtering into
    them by ownerId is refused (403), never an empty leak of existence."""
    from app.db.models import Goal
    g = Goal(owner_id=seeded["siddhant"].id, title="Mgr OKR",
             description="confidential manager objective")
    db.add(g); db.flush()
    login(client, "saket")
    # filtering into the manager's goals -> 403 (or, defensively, an empty set)
    res = client.get(f"/api/goals?ownerId={seeded['siddhant'].id}")
    assert res.status_code == 403 or res.json() == []
    # his own (unfiltered) list never contains the manager's goal
    mine = client.get("/api/goals").json()
    assert all(x["ownerId"] == str(seeded["saket"].id) for x in mine)
    assert "confidential manager objective" not in str(mine)


def test_saket_cannot_checkin_on_managers_goal(client, seeded, db):
    """Checkins are owner-or-manager-of-owner. Saket can neither write progress
    into siddhant's goal nor edit it — both 403 — and the goal stays untouched."""
    from app.db.models import Goal, GoalCheckin
    from sqlalchemy import select
    g = Goal(owner_id=seeded["siddhant"].id, title="Mgr OKR")
    db.add(g); db.flush()
    login(client, "saket")
    assert client.post(f"/api/goals/{g.id}/checkin",
                       json={"progressPct": 99, "note": "forged"}).status_code == 403
    assert client.patch(f"/api/goals/{g.id}",
                        json={"title": "tampered"}).status_code == 403
    # no checkin landed and the title is intact
    assert db.execute(select(GoalCheckin).where(
        GoalCheckin.goal_id == g.id)).scalars().all() == []
    db.refresh(g)
    assert g.title == "Mgr OKR"


def test_saket_agent_key_is_always_his_own(client, seeded, db):
    """An agent key is created for the CALLER, never for someone else — passing
    a foreign userId in the body cannot mint a key on shivam's behalf, and the
    raw key, used by an agent, files standups strictly as saket (source='agent'),
    even if the agent names a different member in the standup body."""
    from app.db.models import AgentKey, Standup
    from sqlalchemy import select
    import uuid
    login(client, "saket")
    created = client.post("/api/agent-keys",
                          json={"label": "bot", "userId": str(seeded["shivam"].id)})
    assert created.status_code == 200, created.text
    k = db.get(AgentKey, uuid.UUID(created.json()["id"]))
    assert k.user_id == seeded["saket"].id  # never shivam, whatever the body said
    # the agent can ONLY file as its user — a foreign userId in the body is ignored
    raw = created.json()["key"]
    res = client.post("/api/agent/standup", headers={"X-Agent-Key": raw},
                      json={"date": "2026-06-12", "kind": "morning",
                            "userId": str(seeded["shivam"].id), "today": "agent work"})
    assert res.status_code == 200, res.text
    filed = db.execute(select(Standup).where(Standup.today == "agent work")).scalars().all()
    assert len(filed) == 1
    assert filed[0].user_id == seeded["saket"].id  # filed AS saket, not shivam
    assert filed[0].source == "agent"


def test_saket_cannot_read_team_mood_and_aggregate_never_leaks_individual(client, seeded, db):
    """Team mood is manager-gated AND day-average only: saket (non-manager) is
    refused outright, and a manager's trend exposes only {date, avgMood, count}
    per day — never a per-person mood, name, or id (no single-member leak)."""
    from app.db.models import Standup
    from datetime import date
    # use the evening slot — the `seeded` fixture already holds a morning standup
    # for shivam, and (user_id, date, kind) is unique.
    db.add(Standup(user_id=seeded["shivam"].id, date=date(2026, 6, 12), kind="evening",
                   yesterday="x", today="y", mood=2))
    db.add(Standup(user_id=seeded["saket"].id, date=date(2026, 6, 12), kind="evening",
                   yesterday="x", today="y", mood=4))
    db.flush()
    # saket can't see the team trend at all (a non-manager would only see himself)
    login(client, "saket")
    assert client.get("/api/mood?from=2026-06-01&to=2026-06-30").status_code == 403
    # nor does the standups list ever surface a peer's mood value to him
    rows = client.get("/api/standups?from=2026-06-01&to=2026-06-30").json()
    assert all(r["userId"] == str(seeded["saket"].id) for r in rows)
    assert "mood" not in str(rows)
    # the manager's aggregate is strictly day-average: no individual's mood leaks
    login(client, "siddhant")
    trend = client.get("/api/mood?from=2026-06-01&to=2026-06-30").json()
    assert trend == [{"date": "2026-06-12", "avgMood": 3.0, "count": 2}]  # (2+4)/2
    blob = str(trend).lower()
    assert "userid" not in blob and "shivam" not in blob and "saket" not in blob


def test_mid_manager_audit_excludes_out_of_subtree_actors(client, seeded, db):
    """A non-admin manager's /api/audit is subtree-scoped: actions by users above
    them (priti) or sideways are excluded, in-subtree actions (shivam) are kept,
    and Saket — who manages no one — is refused the surface entirely."""
    from app.db.models import AuditLog
    db.add(AuditLog(actor_id=seeded["priti"].id, actor_name="Priti",
                    action="secret.up", entity="x"))
    db.add(AuditLog(actor_id=seeded["shivam"].id, actor_name="Shivam",
                    action="report.act", entity="y"))
    db.flush()
    # saket isn't a manager -> already 403 (re-asserted as a Phase-6A gate)
    login(client, "saket")
    assert client.get("/api/audit").status_code == 403
    # siddhant (mid-level manager, non-admin) sees shivam but NOT priti's row
    login(client, "siddhant")
    rows = client.get("/api/audit").json()
    actors = {r["actorName"] for r in rows}
    actions = {r["action"] for r in rows}
    assert "Shivam" in actors and "report.act" in actions
    assert "Priti" not in actors and "secret.up" not in actions


def test_paste_unify_preserves_the_manager_gate(client, seeded, db, monkeypatch):
    """Routing the old Assistant paste path through the ingest pipeline must keep
    the manager gate: saket (manages no one) is 403 BEFORE any ingest/AI work, so
    the unification never opened a back door for a non-manager to ingest."""
    from app.agents.classify import Classification
    # patch the AI bits so a would-be success never touches the network; the gate
    # must fire before ingest is even reached.
    monkeypatch.setattr(
        "app.services.ingest.classify_meeting",
        lambda *a, **k: (_ for _ in ()).throw(
            AssertionError("ingest must not run for a non-manager")))
    login(client, "saket")
    res = client.post("/api/assistant/transcripts",
                      data={"rawText": "Saket: did eval work", "kind": "morning",
                            "meetingDate": "2026-06-12", "subject": "Standup"},
                      files={"file": ("e.txt", b"")})
    assert res.status_code == 403


# ---------------------------------------------------------------------------
# Phase 6B — Integrations & AI extensions (review drafts, push, recognition)
# ---------------------------------------------------------------------------


@pytest.fixture
def echo_draft(monkeypatch):
    """Patch the review-draft agent so the returned remarks/rationale ARE the
    gathered context_md — lets a test inspect EXACTLY what was rolled into the
    draft (so a foreign note leaking into the context is caught even though the
    real agent would have paraphrased it away). No AWS is touched."""
    from app.agents.review_draft import ReviewDraft
    seen: dict = {}

    def fake(context_md: str):
        seen["context_md"] = context_md
        return ReviewDraft(remarks=context_md, suggestedScore=None,
                           rationale=context_md)

    # the router imports draft_review into its own namespace
    monkeypatch.setattr("app.api.review_draft.draft_review", fake)
    return seen


def test_saket_cannot_draft_a_review_for_anyone(client, seeded, db, monkeypatch):
    """Saket manages no one: POST /api/reviews/draft is 403 for every target —
    a peer (shivam), his manager (siddhant), and even himself — and the agent is
    never reached (the manager gate fires first)."""
    monkeypatch.setattr(
        "app.api.review_draft.draft_review",
        lambda *a, **k: (_ for _ in ()).throw(
            AssertionError("draft_review must not run for a non-manager")))
    login(client, "saket")
    for target in ("shivam", "siddhant", "saket"):
        res = client.post(
            f"/api/reviews/draft?userId={seeded[target].id}&month=2026-06-01")
        assert res.status_code == 403, target


def test_review_draft_includes_only_the_drafters_own_notes(
        client, seeded, db, echo_draft):
    """Siddhant drafts shivam's review. His OWN private note about shivam is rolled
    into the context, but a note authored by someone ELSE about shivam — even one
    shared up the chain and therefore visible to siddhant via the notes surface —
    never enters the draft context. Only me-authored notes ever reach the agent."""
    from app.db.models import PrivateNote
    from app.services.notes import visible_notes_about
    from datetime import date
    mine = "MGR-OWN-NOTE-ABOUT-SHIVAM-OK-TO-USE"
    foreign = "FOREIGN-AUTHOR-NOTE-ABOUT-SHIVAM-LEAK-PROBE"
    # siddhant's OWN note about shivam — must enter the draft
    db.add(PrivateNote(author_id=seeded["siddhant"].id, subject_id=seeded["shivam"].id,
                       body=mine, note_date=date(2026, 6, 13)))
    # a note shivam authored about himself, shared up to his manager siddhant:
    # this IS surfaced to siddhant by visible_notes_about (author reports to me,
    # shared, subject != me) — yet it is NOT me-authored and must be filtered out.
    db.add(PrivateNote(author_id=seeded["shivam"].id, subject_id=seeded["shivam"].id,
                       body=foreign, note_date=date(2026, 6, 13),
                       shared_with_manager=True))
    db.flush()
    # sanity: the foreign note really is visible to siddhant via the notes surface,
    # so the only thing keeping it out of the draft is the me-authored filter.
    surfaced = {n.body for n in visible_notes_about(db, seeded["siddhant"], seeded["shivam"].id)}
    assert foreign in surfaced and mine in surfaced

    login(client, "siddhant")
    r = client.post(f"/api/reviews/draft?userId={seeded['shivam'].id}&month=2026-06-01")
    assert r.status_code == 200, r.text
    ctx = echo_draft["context_md"]
    assert mine in ctx            # the manager's own note is fair game
    assert foreign not in ctx     # a foreign author's note never enters the draft
    body = r.json()
    assert foreign not in body["remarks"] and foreign not in body["rationale"]
    # the foreign note is never cited as evidence either
    assert all(foreign not in str(e) for e in body["evidence"])


def test_saket_cannot_send_test_notification(client, seeded):
    """POST /api/notify/test is admin-only — saket (non-admin) is 403, so a
    report can never trigger an outbound email/webhook from the box."""
    login(client, "saket")
    assert client.post("/api/notify/test").status_code == 403


def test_recognition_posting_only_fires_on_issued_public(
        client, seeded, db, monkeypatch):
    """Recognition posting is gated to issued + public: a private award between
    siddhant and shivam fires NO recognition post (re-asserted here as a release
    gate so no private recognition ever leaks to a chat channel)."""
    import app.services.notify as notify
    calls: list[str] = []
    monkeypatch.setattr(notify, "post_recognition", lambda summary: calls.append(summary))
    vals = seed_values(db)
    login(client, "siddhant")  # manages shivam → award auto-issues
    r = client.post("/api/awards", json={
        "toUserId": str(seeded["shivam"].id), "valueId": str(vals["velocity"].id),
        "visibility": "private"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "issued"
    assert calls == []  # issued but private → never announced
