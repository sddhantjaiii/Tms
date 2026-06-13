"""Review-draft agent (B1).

Turns a gathered CONTEXT bundle (markdown) — a month's feedback to a person, the
manager's OWN private notes about them, their tasks, and the existing review —
into a manager-facing draft monthly review. The draft is never persisted: the
manager reads it, then edits the real review themselves.

The agent only suggests a 1-5 performance score when the evidence actually
supports one; otherwise suggestedScore stays null. It cites specifics from the
context rather than inventing work or numbers.
"""
from pydantic import BaseModel, Field
from strands import Agent
from app.agents.bedrock import bedrock_model


class ReviewDraft(BaseModel):
    remarks: str = Field(
        description="Manager-facing draft remarks for the monthly review — concise, "
                    "evidence-grounded prose the manager can edit and keep")
    suggestedScore: float | None = Field(
        default=None,
        description="A suggested 1-5 performance score, ONLY when the evidence clearly "
                    "supports one; otherwise null")
    rationale: str = Field(
        description="A short explanation of the remarks/score that cites the specific "
                    "feedback, notes, and tasks it drew on")


SYSTEM = """You draft a manager-facing monthly performance review for one team member.
You are given a CONTEXT bundle: feedback others gave them this month, the manager's own
private notes about them, their tasks for the month, and any existing review.

Write a draft the manager will read and then edit themselves — it is NOT final and is
never shown to the member.

Rules:
- Use ONLY facts present in the context. Never invent work, feedback, names, or numbers.
- Cite specifics in the rationale (which feedback, which note, which task) so the manager
  can verify every point.
- Suggest a 1-5 score (suggestedScore) ONLY when the context gives enough concrete
  evidence to justify one. If the evidence is thin or absent, leave suggestedScore null
  rather than guessing — a missing score is better than an unfounded one.
- Be fair and specific, not effusive. This is an evaluation aid, not praise copy.
- Keep remarks concise (a short paragraph or a few bullet lines of markdown)."""


def draft_review(context_md: str) -> ReviewDraft:
    agent = Agent(model=bedrock_model(), system_prompt=SYSTEM, callback_handler=None)
    prompt = f"CONTEXT (this month, this person only):\n\n{context_md[:40000]}"
    return agent.structured_output(ReviewDraft, prompt)
