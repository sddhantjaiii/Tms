from app.db import models

def test_tables_and_key_columns_exist():
    t = models.Base.metadata.tables
    assert set(t) >= {
        "users", "projects", "monthly_reviews", "tasks",
        "standups", "transcripts", "ai_proposals", "audit_log",
    }
    users = t["users"]
    assert users.c.manager_id is not None
    assert users.c.allocation_pct.default.arg == 100
    standups = t["standups"]
    names = {c.name for c in standups.columns}
    assert {"user_id", "date", "kind", "yesterday", "today", "blockers", "source"} <= names
