import os
import pytest

needs_aws = pytest.mark.skipif(
    not (os.environ.get("AWS_ACCESS_KEY_ID") or os.environ.get("AWS_PROFILE")),
    reason="no AWS credentials in env",
)

@needs_aws
@pytest.mark.bedrock
def test_extraction_smoke():
    from app.agents.extraction import extract_from_transcript
    out = extract_from_transcript(
        "Saket Thakur: Yesterday I finished the eval suite. Today I start fine-tuning. "
        "No blockers.", "morning", ["Saket Thakur"], [])
    assert out.entries and out.entries[0].memberName.lower().startswith("saket")
