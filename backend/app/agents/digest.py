from strands import Agent
from app.agents.bedrock import bedrock_model

SYSTEM = ("You write crisp weekly team digests for an engineering manager. "
          "Plain text with short sections: Highlights, Risks & Blockers, "
          "People watch-outs, Suggested actions. No fluff, no markdown headers "
          "bigger than a line. Max ~250 words.")


def generate_digest(context: str) -> str:
    agent = Agent(model=bedrock_model(), system_prompt=SYSTEM, callback_handler=None)
    return str(agent(context))
