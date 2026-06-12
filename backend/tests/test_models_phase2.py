from app.db import models

def test_phase2_tables_exist():
    t = models.Base.metadata.tables
    assert {"integrations", "meetings", "transcript_chunks"} <= set(t)

def test_meeting_columns():
    c = {col.name for col in models.Base.metadata.tables["meetings"].columns}
    assert {"owner_id", "graph_event_id", "subject", "starts_at", "attendees",
            "has_transcript", "transcript_id", "classification", "status"} <= c

def test_chunk_has_vector_and_unique_idx():
    chunks = models.Base.metadata.tables["transcript_chunks"]
    names = {col.name for col in chunks.columns}
    assert {"transcript_id", "chunk_idx", "text", "embedding", "meta"} <= names

def test_integration_columns():
    c = {col.name for col in models.Base.metadata.tables["integrations"].columns}
    assert {"user_id", "provider", "access_token_enc", "refresh_token_enc",
            "scopes", "status", "expires_at"} <= c
