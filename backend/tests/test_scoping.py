"""Phase 6A — B5 org-scoping.
The org-wide list surfaces (GET /api/audit, dashboard recentAudit) must be
subtree-scoped: a non-admin manager only sees actions by users in their own
subtree; an admin still sees everything. assistant.py transcript scoping is
owned by B6 and is NOT covered here."""
from datetime import datetime, timedelta

from tests.conftest import login


def _audit(db, org, name, action, *, when, actor_name=None):
    """Insert an AuditLog row whose actor is org[name] (or System when name is
    None). `when` orders the rows so 'recent' / limit behaviour is deterministic."""
    from app.db.models import AuditLog
    actor = org[name] if name else None
    db.add(AuditLog(
        actor_id=actor.id if actor else None,
        actor_name=(actor.name if actor else (actor_name or "System")),
        action=action, entity="task", entity_id="t1", created_at=when,
    ))


def _seed_audit(db, org):
    """One audit row per actor across + outside siddhant's subtree, plus a
    System (NULL actor) row. siddhant's subtree = {siddhant, shivam, saket,
    paras}; satish + priti are upward / out-of-subtree."""
    base = datetime(2026, 6, 13, 9, 0, 0)
    rows = [
        ("siddhant", "siddhant.update"),
        ("shivam", "shivam.update"),
        ("saket", "saket.update"),
        ("paras", "paras.update"),
        ("satish", "satish.update"),    # out of siddhant's subtree (upward)
        ("priti", "priti.update"),      # out of siddhant's subtree (root)
        (None, "system.cron"),          # System row, NULL actor_id
    ]
    for i, (name, action) in enumerate(rows):
        _audit(db, org, name, action, when=base + timedelta(minutes=i))
    db.flush()


# ---------------------------------------------------------------------------
# GET /api/audit
# ---------------------------------------------------------------------------

def test_audit_excludes_out_of_subtree_actors(client, org, db):
    """A mid-level manager (siddhant) sees audit rows for his subtree only —
    never satish/priti (upward) nor the System row."""
    _seed_audit(db, org)
    login(client, "siddhant")
    res = client.get("/api/audit")
    assert res.status_code == 200, res.text
    actions = {r["action"] for r in res.json()}
    # in-subtree actors are present
    assert {"siddhant.update", "shivam.update", "saket.update",
            "paras.update"} <= actions
    # out-of-subtree actors and the System row are excluded
    assert "satish.update" not in actions
    assert "priti.update" not in actions
    assert "system.cron" not in actions


def test_audit_admin_sees_all(client, org, db):
    """An admin's /api/audit stays global: every row, including out-of-subtree
    actors and the System (NULL actor) row, is visible."""
    _seed_audit(db, org)
    org["siddhant"].is_admin = True
    db.flush()
    login(client, "siddhant")
    res = client.get("/api/audit")
    assert res.status_code == 200, res.text
    actions = {r["action"] for r in res.json()}
    assert {"siddhant.update", "shivam.update", "saket.update", "paras.update",
            "satish.update", "priti.update", "system.cron"} <= actions


def test_audit_higher_manager_subtree_includes_lower(client, org, db):
    """satish manages siddhant's whole subtree: his /api/audit includes siddhant
    and siddhant's reports, but still not priti (his own manager) nor System."""
    _seed_audit(db, org)
    login(client, "satish")
    res = client.get("/api/audit")
    assert res.status_code == 200, res.text
    actions = {r["action"] for r in res.json()}
    assert {"satish.update", "siddhant.update", "shivam.update"} <= actions
    assert "priti.update" not in actions
    assert "system.cron" not in actions


def test_audit_non_manager_still_403(client, org, db):
    """Scoping doesn't loosen the manager gate: saket (manages no one) is 403,
    not an empty 200."""
    _seed_audit(db, org)
    login(client, "saket")
    assert client.get("/api/audit").status_code == 403


# ---------------------------------------------------------------------------
# dashboard recentAudit
# ---------------------------------------------------------------------------

def test_dashboard_recent_audit_scoped(client, org, db):
    """dashboard recentAudit is subtree-scoped exactly like /api/audit: a
    non-admin manager never sees out-of-subtree or System rows there."""
    _seed_audit(db, org)
    login(client, "siddhant")
    d = client.get("/api/dashboard?month=2026-06-01").json()
    actions = {r["action"] for r in d["recentAudit"]}
    assert {"siddhant.update", "shivam.update", "saket.update",
            "paras.update"} <= actions
    assert "satish.update" not in actions
    assert "priti.update" not in actions
    assert "system.cron" not in actions


def test_dashboard_recent_audit_admin_global(client, org, db):
    """An admin's dashboard recentAudit stays global (subject to the limit of 8,
    newest-first) and includes out-of-subtree + System rows."""
    _seed_audit(db, org)
    org["siddhant"].is_admin = True
    db.flush()
    login(client, "siddhant")
    d = client.get("/api/dashboard?month=2026-06-01").json()
    actions = {r["action"] for r in d["recentAudit"]}
    # the 7 seeded rows all fit under the limit of 8
    assert {"satish.update", "priti.update", "system.cron"} <= actions
