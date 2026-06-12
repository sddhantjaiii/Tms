import os
import pytest
from datetime import date

needs_aws = pytest.mark.skipif(
    not (os.environ.get("AWS_ACCESS_KEY_ID") or os.environ.get("AWS_PROFILE")),
    reason="no AWS credentials in env")


@needs_aws
@pytest.mark.bedrock
def test_utilization_analyzer_splits_effort():
    from app.agents.utilization import analyze_effort
    text = ("Yesterday I spent most of the day on the AI Platform model training "
            "pipeline, and about an hour helping on the Web Applications API.")
    items = analyze_effort(text, ["AI Platform Development", "Web Applications", "Infrastructure"])
    assert items, "expected at least one effort item"
    total = sum(i.effortPct for i in items)
    assert 80 <= total <= 120, f"effort should sum to ~100, got {total}"
    assert any("ai platform" in i.projectName.lower() for i in items)


@needs_aws
@pytest.mark.bedrock
def test_rollup_summarizes_team_day():
    from app.agents.rollup import summarize_team_day
    team = ("Saket: yesterday finished the eval suite; today fine-tuning; no blockers.\n"
            "Shivam: CI/CD migration done; today cloud arch; blocked on networking for VPC peering.")
    out = summarize_team_day(team, ["Saket", "Shivam"])
    assert out.summaryMd and len(out.summaryMd) > 20
    assert "vpc" in out.summaryMd.lower() or "block" in out.summaryMd.lower()


@needs_aws
@pytest.mark.bedrock
def test_brief_writer_produces_sections():
    from app.agents.brief import write_brief
    ctx = ("Team: Shivam (On Track 12/12), Saket (Delayed 5/10, behind on fine-tuning).\n"
           "Open blockers: Shivam blocked on networking for VPC peering.\n"
           "Worth a 1:1: Saket has flagged the same fine-tuning blocker 3 standups running.")
    out = write_brief(ctx, "manager of the AI team")
    assert out.contentMd and len(out.contentMd) > 40
    low = out.contentMd.lower()
    assert "saket" in low or "shivam" in low


@needs_aws
@pytest.mark.bedrock
def test_brief_refresh_endpoint_caches(client, org, db):
    from tests.conftest import login
    login(client, "siddhant")
    res = client.post("/api/brief/refresh?kind=morning")
    assert res.status_code == 200
    body = res.json()
    assert body["contentMd"]
    cached = client.get("/api/brief?kind=morning").json()
    assert cached and cached["id"] == body["id"]
