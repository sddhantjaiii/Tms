import boto3
from strands.models import BedrockModel
from app.core.config import get_settings


def bedrock_model() -> BedrockModel:
    """Default boto3 credential chain: env keys, shared config, SSO/CLI login.
    The Bedrock bearer-token path is intentionally NOT supported (per spec).
    Note: BedrockModel uses boto_session= (not session=) per strands API."""
    s = get_settings()
    session = boto3.Session(region_name=s.AWS_REGION)
    return BedrockModel(boto_session=session, model_id=s.BEDROCK_MODEL_ID)
