from datetime import datetime

from tests.conftest import login
from app.db.models import Meeting


def _mk(db, owner, subject, starts_at):
    m = Meeting(owner_id=owner.id, subject=subject, starts_at=starts_at,
                classification="standup", source="manual", status="new")
    db.add(m)
    db.flush()
    return m


def test_meetings_group_by_day_sorted(client, org, db):
    # siddhant owns three meetings on two distinct days in June 2026.
    _mk(db, org["siddhant"], "Standup A", datetime(2026, 6, 3, 9, 0))
    _mk(db, org["siddhant"], "Standup B", datetime(2026, 6, 3, 14, 0))
    _mk(db, org["siddhant"], "Standup C", datetime(2026, 6, 10, 10, 0))
    login(client, "siddhant")
    days = client.get("/api/calendar", params={"month": "2026-06-01"}).json()
    assert [d["date"] for d in days] == ["2026-06-03", "2026-06-10"]  # sorted, only non-empty
    assert len(days[0]["meetings"]) == 2 and len(days[1]["meetings"]) == 1
    m = days[0]["meetings"][0]
    assert set(m) == {"id", "subject", "ownerName", "startsAt", "classification",
                      "hasTranscript", "transcriptId", "source", "status"}
    assert m["ownerName"] == "Siddhant"


def test_saket_is_not_a_manager_403(client, org, db):
    # saket is a leaf report -> not a manager -> gated out entirely.
    _mk(db, org["siddhant"], "Manager standup", datetime(2026, 6, 5, 9, 0))
    _mk(db, org["saket"], "My standup", datetime(2026, 6, 5, 9, 0))
    login(client, "saket")
    res = client.get("/api/calendar", params={"month": "2026-06-01"})
    assert res.status_code == 403
    # saket sees NONE of siddhant's meetings (and can't reach the endpoint at all)
    assert res.json() == {"detail": "Manager access required"}


def test_subtree_scoped_manager_sees_only_own_subtree(client, org, db):
    # priti (root) sees the whole org incl. satish's subtree; satish does NOT see priti.
    _mk(db, org["priti"], "Priti meeting", datetime(2026, 6, 7, 9, 0))
    _mk(db, org["siddhant"], "Siddhant meeting", datetime(2026, 6, 7, 11, 0))
    login(client, "satish")
    days = client.get("/api/calendar", params={"month": "2026-06-01"}).json()
    subjects = {mt["subject"] for d in days for mt in d["meetings"]}
    assert "Siddhant meeting" in subjects   # in satish's subtree
    assert "Priti meeting" not in subjects  # priti is upward -> excluded


def test_empty_month_returns_empty_list(client, org, db):
    _mk(db, org["siddhant"], "June meeting", datetime(2026, 6, 4, 9, 0))
    login(client, "siddhant")
    days = client.get("/api/calendar", params={"month": "2026-07-01"}).json()
    assert days == []
