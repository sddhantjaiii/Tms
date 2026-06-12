from app.db import models

def test_phase3_tables_exist():
    t = models.Base.metadata.tables
    assert {"private_notes", "talking_points", "chat_sessions", "chat_messages"} <= set(t)

def test_private_note_columns():
    c = {col.name for col in models.Base.metadata.tables["private_notes"].columns}
    assert {"author_id", "subject_id", "body", "note_date",
            "shared_with_manager", "created_via"} <= c

def test_talking_point_columns():
    c = {col.name for col in models.Base.metadata.tables["talking_points"].columns}
    assert {"owner_id", "with_user_id", "body", "source_type", "source_id", "resolved"} <= c

def test_chat_message_columns():
    c = {col.name for col in models.Base.metadata.tables["chat_messages"].columns}
    assert {"session_id", "role", "content", "tool_calls"} <= c
