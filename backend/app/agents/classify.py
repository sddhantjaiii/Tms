from typing import Literal
from pydantic import BaseModel, Field
from strands import Agent
from app.agents.bedrock import bedrock_model

MeetingType = Literal["standup", "one_on_one", "leadership", "project", "other"]


class Classification(BaseModel):
    classification: MeetingType = Field(
        description="The single best-fit meeting type")
    reason: str = Field(description="One short sentence justifying the choice")


SYSTEM = """You classify an internal IT-team meeting from its title, attendees, and a content snippet.
Types:
- standup: a recurring daily/team sync where members report yesterday/today/blockers.
- one_on_one: a 1:1 between exactly two people, usually a manager and a report.
- leadership: a meeting whose attendees are mostly leads/executives (strategy, planning, cross-team).
- project: a discussion focused on a specific project's scope, design, or kickoff — may introduce NEW work.
- other: anything that fits none of the above.
Pick exactly one. Be decisive."""


def classify_meeting(subject: str, attendees: list[str], snippet: str) -> Classification:
    agent = Agent(model=bedrock_model(), system_prompt=SYSTEM, callback_handler=None)
    prompt = (f"Subject: {subject or '(none)'}\n"
              f"Attendees: {', '.join(attendees) or '(unknown)'}\n"
              f"Transcript snippet:\n{snippet[:4000]}")
    return agent.structured_output(Classification, prompt)
