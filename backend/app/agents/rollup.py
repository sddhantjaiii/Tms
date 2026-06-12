from pydantic import BaseModel, Field
from strands import Agent
from app.agents.bedrock import bedrock_model


class RollupSummary(BaseModel):
    summaryMd: str = Field(
        description="A concise markdown summary of the team's day for a manager")


def summarize_team_day(team_text: str, member_names: list[str]) -> RollupSummary:
    """Summarize a team's standups for one day into a manager-facing rollup."""
    names = ", ".join(member_names) or "(no members)"
    system = f"""You write the end-of-day team rollup a manager reads before a 1:1 or review.
Team members: {names}.
You are given each member's standup for the day (what they did, plan, and blockers).
Write a tight markdown summary that a busy manager can skim:
- Lead with 1-2 sentences on overall team progress.
- A short bullet list of notable progress per person (only where there is signal).
- A "Blockers" section calling out anyone who is stuck and who/what they need.
Rules:
- Be factual. Never invent work, status, or blockers that weren't stated.
- Keep it brief (well under ~250 words). Use markdown (headings/bullets/**bold**)."""
    agent = Agent(model=bedrock_model(), system_prompt=system, callback_handler=None)
    return agent.structured_output(RollupSummary, f"Team standups for the day:\n\n{team_text[:40000]}")
