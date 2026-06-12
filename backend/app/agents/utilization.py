from pydantic import BaseModel, Field
from strands import Agent
from app.agents.bedrock import bedrock_model


class EffortItem(BaseModel):
    projectName: str = Field(description="Project this effort applies to, matched to a visible project name when possible")
    effortPct: int = Field(ge=0, le=100, description="Share of the day's effort spent on this project (0-100)")
    rationale: str = Field(default="", description="One short sentence grounding the estimate in what was said")


class EffortBreakdown(BaseModel):
    items: list[EffortItem] = Field(default_factory=list)


def analyze_effort(standup_text: str, project_names: list[str]) -> list[EffortItem]:
    """Estimate how a person split their day's effort across projects, from their
    standup text. Conservative: only attribute effort that is grounded in the
    text; effort across projects should sum to roughly 100 for the day."""
    if not standup_text.strip():
        return []
    names = ", ".join(project_names) if project_names else "(no known projects)"
    system = f"""You estimate how an IT team member split their working day across projects, using only their standup notes.
Rules:
- Known project names (prefer matching these exactly when the work clearly maps to one): {names}.
- If work doesn't map to a known project, use a concise descriptive name from the text; never invent projects that weren't mentioned.
- Be conservative: only attribute effort that is grounded in what was actually said. Do not pad.
- effortPct values across all projects should sum to roughly 100 for the day (a single-project day is just one item at ~100).
- Keep each rationale to one short sentence quoting or paraphrasing the relevant work."""
    agent = Agent(model=bedrock_model(), system_prompt=system, callback_handler=None)
    result = agent.structured_output(
        EffortBreakdown, f"Standup notes:\n\n{standup_text[:20000]}")
    return result.items
