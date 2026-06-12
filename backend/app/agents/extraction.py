from typing import Literal
from pydantic import BaseModel, Field
from strands import Agent
from app.agents.bedrock import bedrock_model


class StandupEntry(BaseModel):
    memberName: str = Field(description="Speaker's name exactly as best identified")
    yesterday: str = Field(default="", description="What they completed / did")
    today: str = Field(default="", description="What they plan to do next")
    blockers: str = Field(default="", description="Blockers or dependencies mentioned")


class TaskUpdateOut(BaseModel):
    memberName: str
    taskTitle: str = Field(description="Existing task this update refers to")
    newStatus: Literal["Not Started", "In Progress", "Blocked", "Done"] | None = None
    percentComplete: int | None = Field(default=None, ge=0, le=100)
    update: str = Field(description="One-line progress note for the task")
    blockers: str | None = None


class NewTaskOut(BaseModel):
    memberName: str
    taskTitle: str
    note: str | None = None


class StandupExtraction(BaseModel):
    summary: str = Field(description="2-3 sentence neutral summary of the meeting")
    entries: list[StandupEntry]
    taskUpdates: list[TaskUpdateOut]
    newTasks: list[NewTaskOut]


def extract_from_transcript(raw: str, kind: str, member_names: list[str],
                            existing_tasks: list[dict]) -> StandupExtraction:
    tasks_txt = "\n".join(f"  - {t['member']}: {t['title']}" for t in existing_tasks) or "  (none)"
    system = f"""You extract structured standup data from meeting transcripts for an IT team.
Rules:
- Map speakers to these team members (fuzzy-match nicknames/diarization labels): {", ".join(member_names)}.
- If a speaker can't be confidently mapped to a listed member, still include them with your best-guess name.
- This is a {kind} standup. For "morning": yesterday = work done since last standup, today = plan for today. For "evening": yesterday = what got done today, today = plan for tomorrow.
- Existing tasks per member (use EXACT titles when an update refers to one):
{tasks_txt}
- Be conservative with status changes and percentages. Never invent work that wasn't said.
- Keep every field concise (max ~2 sentences)."""
    agent = Agent(model=bedrock_model(), system_prompt=system, callback_handler=None)
    return agent.structured_output(StandupExtraction, f"Transcript:\n\n{raw[:60000]}")
