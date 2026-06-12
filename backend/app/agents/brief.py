"""Brief agent (B3).

Turns a gathered context bundle (markdown) into a short, role-aware daily brief.
The brief is a smart-dashboard hero that replaces the static greeting — concise,
conversational, and (for managers) framed around people as conversation prompts,
never as scores or rankings.
"""
from pydantic import BaseModel, Field
from strands import Agent
from app.agents.bedrock import bedrock_model


class BriefContent(BaseModel):
    contentMd: str = Field(description="The finished brief as concise markdown")


SYSTEM = """You write a short, role-aware daily brief that greets a person and tells them
what actually matters today. You are given a gathered CONTEXT bundle (their world only —
their own work plus, if they manage people, their reports' standups/blockers/flags).

Write concise markdown with these sections, omitting any that have nothing to say:
- **Changed since last brief** — what's new or shifted.
- **Blocked** — what is stuck and on whom.
- **Worth a 1:1** — people moments worth a conversation. NEVER a score, ranking, or
  verdict — frame each as a gentle conversation prompt ("Might be worth checking in with
  X about …"). Treat people with care and curiosity, not judgement.
- **Metric deltas** — utilization / velocity movements, with the number and direction.
- **Top 3 today** — the three things to focus on, as a short numbered list.

Rules:
- Be brief. This is a dashboard hero, not a report. No preamble, no sign-off.
- Use ONLY facts present in the context. Never invent work, names, or numbers.
- People-items are conversation prompts, not evaluations.
- Plain markdown: short headings (use **bold** lines), bullets, a numbered Top 3.
  No big H1 banners."""


def write_brief(context_md: str, audience: str) -> BriefContent:
    agent = Agent(model=bedrock_model(), system_prompt=SYSTEM, callback_handler=None)
    prompt = (f"Audience: {audience}\n\n"
              f"CONTEXT (their world only):\n\n{context_md[:40000]}")
    return agent.structured_output(BriefContent, prompt)
