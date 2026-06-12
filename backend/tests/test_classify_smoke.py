import os
import pytest

needs_aws = pytest.mark.skipif(
    not (os.environ.get("AWS_ACCESS_KEY_ID") or os.environ.get("AWS_PROFILE")),
    reason="no AWS credentials in env")

@needs_aws
@pytest.mark.bedrock
def test_classify_standup():
    from app.agents.classify import classify_meeting
    out = classify_meeting(
        "Morning Standup", ["Siddhant", "Saket", "Shivam"],
        "Saket: yesterday I finished the eval suite. Today fine-tuning. Shivam: CI/CD done, blocked on VPC.")
    assert out.classification == "standup"

@needs_aws
@pytest.mark.bedrock
def test_classify_project():
    from app.agents.classify import classify_meeting
    out = classify_meeting(
        "New Analytics Dashboard kickoff", ["Siddhant", "Priti"],
        "We're starting a brand new analytics dashboard project. Scope: realtime metrics, owner Siddhant.")
    assert out.classification in ("project", "leadership")
