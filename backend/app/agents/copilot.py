from strands import Agent
from app.agents.bedrock import bedrock_model
from app.agents.copilot_tools import ALL_TOOLS

SYSTEM = """You are Pulse, a manager's copilot for an IT team. You help the signed-in
manager understand their team and act on it. You can:
- record private notes about people they manage (these are confidential to them),
- look up team status (reviews, tasks, blockers) via team_snapshot,
- search meeting transcripts and cite what was said,
- add talking points to their 1:1 agendas,
- award company-values recognition badges to team members.

Rules:
- Use a tool whenever it would ground your answer; never invent team data.
- When the user expresses a concern or feedback about a report ("X wasted time today",
  "Y argued in standup", "Z didn't finish their hours"), call record_private_note —
  that is exactly what private notes are for. Default share_with_manager to false
  unless they say to share it up.
- When you cite transcripts, mention the meeting subject and date.
- Be concise and direct. You are talking to a busy manager."""


def run_copilot(db, user, message: str, history: list[dict]) -> dict:
    """Run one copilot turn.
    history: prior messages as [{"role": "user"|"assistant", "content": str}].
    Returns {"reply": str, "toolCalls": [{"tool": str, "summary": str}]}."""
    agent = Agent(model=bedrock_model(), system_prompt=SYSTEM, tools=ALL_TOOLS,
                  messages=[{"role": m["role"], "content": [{"text": m["content"]}]}
                            for m in history],
                  callback_handler=None)
    result = agent(message, invocation_state={"db": db, "user": user})

    tool_calls: list[dict] = []
    # walk the agent's messages for this turn to surface tool usage in the UI
    for msg in agent.messages:
        for block in (msg.get("content") or []):
            if isinstance(block, dict) and "toolUse" in block:
                tu = block["toolUse"]
                tool_calls.append({"tool": tu.get("name", "tool"),
                                   "summary": _summarize(tu.get("name", ""), tu.get("input", {}))})
    reply = str(result)
    return {"reply": reply, "toolCalls": tool_calls}


def _summarize(tool: str, inp: dict) -> str:
    if tool == "record_private_note":
        share = " (shared up)" if inp.get("share_with_manager") else ""
        return f"Recorded a private note about {inp.get('subject_name', '?')}{share}"
    if tool == "add_talking_point":
        return f"Added a 1:1 talking point with {inp.get('with_member_name', '?')}"
    if tool == "award_badge":
        return f"Awarded a {inp.get('value_key', '?')} badge to {inp.get('member_name', '?')}"
    if tool == "search_transcripts":
        return f"Searched transcripts for \"{inp.get('query', '')}\""
    if tool == "team_snapshot":
        return "Looked up team status"
    return tool
