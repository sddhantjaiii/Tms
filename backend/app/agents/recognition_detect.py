from pydantic import BaseModel, Field
from strands import Agent
from app.agents.bedrock import bedrock_model


class DetectedKudos(BaseModel):
    memberName: str = Field(description="The praised member's name exactly as best identified")
    valueKey: str = Field(description="One of: customer_first, velocity, ownership, people, be_bold, community")
    note: str = Field(description="One short sentence describing the praise-worthy moment")
    quote: str = Field(description="The exact transcript line that evidences the moment")


class Detected(BaseModel):
    items: list[DetectedKudos]


SYSTEM = """You read an internal IT-team meeting transcript and spot genuinely praise-worthy moments
worth recognizing — someone helped a teammate, shipped something, unblocked others, or went above
and beyond. Map each to ONE of these company value keys:
- customer_first: put the customer's needs first.
- velocity: shipped fast / kept momentum.
- ownership: took responsibility end-to-end, unblocked, drove to done.
- people: helped, mentored, or supported a teammate.
- be_bold: took a brave, ambitious, or non-obvious bet.
- community: strengthened the team or wider community.
Be CONSERVATIVE: only flag clear, standout moments. If nothing clearly stands out, return an empty
list. Quote the exact transcript line that evidences each moment."""


def detect_recognitions(raw: str, member_names: list[str]) -> list[DetectedKudos]:
    agent = Agent(model=bedrock_model(), system_prompt=SYSTEM, callback_handler=None)
    prompt = (f"Team members: {', '.join(member_names) or '(unknown)'}\n"
              f"Transcript:\n\n{raw[:30000]}")
    return agent.structured_output(Detected, prompt).items
