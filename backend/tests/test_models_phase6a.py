from datetime import date, datetime
from decimal import Decimal

from app.db import models
from app.services.agent_auth import generate_key, verify_agent_key
from app.services.goals_svc import checkin_out, goal_out


def test_phase6a_tables_exist():
    t = models.Base.metadata.tables
    assert {"goals", "goal_checkins", "agent_keys"} <= set(t)


def test_goal_columns():
    c = {col.name for col in models.Base.metadata.tables["goals"].columns}
    assert {"owner_id", "title", "description", "target_date", "status",
            "created_at", "updated_at"} <= c


def test_goal_checkin_columns():
    c = {col.name for col in models.Base.metadata.tables["goal_checkins"].columns}
    assert {"goal_id", "by_user_id", "progress_pct", "note", "created_at"} <= c


def test_agent_key_columns():
    c = {col.name for col in models.Base.metadata.tables["agent_keys"].columns}
    assert {"user_id", "key_hash", "label", "active", "created_at",
            "last_used_at"} <= c


def test_new_columns_added():
    s = {col.name for col in models.Base.metadata.tables["standups"].columns}
    t = {col.name for col in models.Base.metadata.tables["tasks"].columns}
    assert "mood" in s
    assert "estimate_hours" in t
    assert "actual_hours" in t


def test_phase6a_indexes_present():
    idx = {
        i.name
        for tbl in ("goals", "goal_checkins", "agent_keys")
        for i in models.Base.metadata.tables[tbl].indexes
    }
    assert {"goals_owner_status_idx", "checkins_goal_idx", "agentkeys_user_idx"} <= idx


def test_goal_out_shape(db, org):
    g = models.Goal(owner_id=org["shivam"].id, title="Ship billing v2",
                    description="OKR for Q2", target_date=date(2026, 9, 30),
                    status="active")
    db.add(g); db.flush(); db.refresh(g)
    db.refresh(g, attribute_names=["owner"])
    out = goal_out(g)
    assert set(out.keys()) == {"id", "ownerId", "ownerName", "title", "description",
                               "targetDate", "status", "latestProgress", "checkins"}
    assert out["ownerId"] == str(org["shivam"].id)
    assert out["ownerName"] == org["shivam"].name
    assert out["title"] == "Ship billing v2"
    assert out["description"] == "OKR for Q2"
    assert out["targetDate"] == "2026-09-30"
    assert out["status"] == "active"
    assert out["latestProgress"] is None
    assert out["checkins"] == []


def test_goal_out_with_checkins(db, org):
    g = models.Goal(owner_id=org["shivam"].id, title="Reduce latency")
    db.add(g); db.flush()
    newer = models.GoalCheckin(goal_id=g.id, by_user_id=org["siddhant"].id,
                               progress_pct=70, note="halfway there")
    older = models.GoalCheckin(goal_id=g.id, by_user_id=org["shivam"].id,
                               progress_pct=30, note="started")
    db.add_all([newer, older]); db.flush()
    db.refresh(g, attribute_names=["owner"])
    # latest-first ordering supplied by the caller; serializer reads rows[0]
    out = goal_out(g, checkins=[newer, older])
    assert out["latestProgress"] == 70
    assert len(out["checkins"]) == 2
    assert out["checkins"][0]["progressPct"] == 70


def test_checkin_out_shape(db, org):
    g = models.Goal(owner_id=org["shivam"].id, title="x")
    db.add(g); db.flush()
    c = models.GoalCheckin(goal_id=g.id, by_user_id=org["siddhant"].id,
                           progress_pct=42, note="on track")
    db.add(c); db.flush(); db.refresh(c)
    out = checkin_out(c)
    assert set(out.keys()) == {"id", "goalId", "byUserId", "progressPct", "note",
                               "createdAt"}
    assert out["goalId"] == str(g.id)
    assert out["byUserId"] == str(org["siddhant"].id)
    assert out["progressPct"] == 42
    assert out["note"] == "on track"
    assert isinstance(out["createdAt"], str)


def test_checkin_out_null_by_user(db, org):
    g = models.Goal(owner_id=org["shivam"].id, title="x")
    db.add(g); db.flush()
    c = models.GoalCheckin(goal_id=g.id, by_user_id=None, progress_pct=10)
    db.add(c); db.flush(); db.refresh(c)
    out = checkin_out(c)
    assert out["byUserId"] is None
    assert out["note"] is None


def test_task_out_hours_fields(db, org):
    from app.api.tasks import task_out
    from app.services.dates import month_key
    t = models.Task(user_id=org["shivam"].id, title="Build report", month=month_key(),
                    estimate_hours=Decimal("8.0"), actual_hours=Decimal("10.5"))
    db.add(t); db.flush()
    db.refresh(t, attribute_names=["user"])
    out = task_out(t)
    assert out["estimateHours"] == 8.0
    assert out["actualHours"] == 10.5
    assert out["hoursVariance"] == 2.5


def test_task_out_hours_none_variance(db, org):
    from app.api.tasks import task_out
    from app.services.dates import month_key
    t = models.Task(user_id=org["shivam"].id, title="No hours", month=month_key())
    db.add(t); db.flush()
    db.refresh(t, attribute_names=["user"])
    out = task_out(t)
    assert out["estimateHours"] is None
    assert out["actualHours"] is None
    assert out["hoursVariance"] is None


def test_task_out_hours_partial_variance_none(db, org):
    from app.api.tasks import task_out
    from app.services.dates import month_key
    t = models.Task(user_id=org["shivam"].id, title="Estimate only",
                    month=month_key(), estimate_hours=Decimal("5.0"))
    db.add(t); db.flush()
    db.refresh(t, attribute_names=["user"])
    out = task_out(t)
    assert out["estimateHours"] == 5.0
    assert out["actualHours"] is None
    assert out["hoursVariance"] is None  # needs both present


def test_agent_key_roundtrip(db, org):
    raw, h = generate_key()
    assert raw.startswith("pak_")
    assert len(h) == 64  # sha256 hex
    assert raw != h
    key = models.AgentKey(user_id=org["saket"].id, key_hash=h, label="ci-bot")
    db.add(key); db.flush()
    # correct raw resolves to the key's user and stamps last_used_at
    resolved = verify_agent_key(db, raw)
    assert resolved is not None
    assert resolved.id == org["saket"].id
    db.refresh(key)
    assert key.last_used_at is not None


def test_agent_key_bad_and_inactive(db, org):
    raw, h = generate_key()
    key = models.AgentKey(user_id=org["saket"].id, key_hash=h, active=True)
    db.add(key); db.flush()
    assert verify_agent_key(db, "pak_not-a-real-key") is None
    assert verify_agent_key(db, "") is None
    # revoking the key (active=False) makes it stop resolving
    key.active = False
    db.flush()
    assert verify_agent_key(db, raw) is None


def test_agent_key_unique_hashes():
    raw1, h1 = generate_key()
    raw2, h2 = generate_key()
    assert raw1 != raw2
    assert h1 != h2
