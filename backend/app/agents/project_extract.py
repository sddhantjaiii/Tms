from pydantic import BaseModel, Field
from strands import Agent
from app.agents.bedrock import bedrock_model


class DetectedProject(BaseModel):
    isNewProject: bool = Field(description="True only if a clearly NEW project/initiative was introduced")
    name: str = Field(default="", description="Concise project name (empty if none)")
    description: str = Field(default="", description="1-2 sentence scope (empty if none)")


SYSTEM = ("You read a project-discussion transcript and decide whether it introduces a "
          "genuinely NEW project or initiative (not an update to existing work). "
          "Only set isNewProject=true when a new, named piece of work is clearly being kicked off.")


def detect_new_project(raw: str) -> DetectedProject:
    agent = Agent(model=bedrock_model(), system_prompt=SYSTEM, callback_handler=None)
    return agent.structured_output(DetectedProject, f"Transcript:\n\n{raw[:30000]}")
