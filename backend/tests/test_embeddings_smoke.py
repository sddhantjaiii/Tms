import os
import pytest
from app.agents.embeddings import chunk_text


def test_chunk_text_splits_and_returns_nonempty():
    text = "\n".join(f"line number {i} with some words" for i in range(200))
    chunks = chunk_text(text, target_chars=300, overlap=50)
    assert len(chunks) > 1
    assert all(c.strip() for c in chunks)


def test_chunk_text_short_input_single_chunk():
    assert chunk_text("just one line") == ["just one line"]


needs_aws = pytest.mark.skipif(
    not (os.environ.get("AWS_ACCESS_KEY_ID") or os.environ.get("AWS_PROFILE")),
    reason="no AWS credentials in env")


@needs_aws
@pytest.mark.bedrock
def test_embed_text_returns_1024():
    from app.agents.embeddings import embed_text
    v = embed_text("Pulse standup: finished the eval suite.")
    assert len(v) == 1024
    assert isinstance(v[0], float)
