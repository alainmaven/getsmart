from functools import cache

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings

RETRYABLE = {
    "ThrottlingException",
    "ServiceUnavailableException",
    "ModelNotReadyException",
    "InternalServerException",
}


class LLMError(Exception):
    def __init__(self, message, *, code="Unknown", retryable=False):
        super().__init__(message)
        self.code = code
        self.retryable = retryable


@cache
def get_client():

    # Local dev: the profile from .env. On AWS: None, so boto3 uses the task role.
    session = boto3.Session(profile_name=settings.AWS_PROFILE)

    return session.client(
        "bedrock-runtime",
        region_name=settings.BEDROCK_REGION,
        config=Config(
            retries={"mode": "adaptive", "max_attempts": 5}, read_timeout=120
        ),
    )


def converse_stream(
    messages, *, system, max_tokens=None, temperature=0.3, tool_config=None
):
    kwargs = {
        "modelId": settings.BEDROCK_CHAT_MODEL_ID,
        "system": [{"text": system}],
        "messages": messages,
        "inferenceConfig": {
            "maxTokens": max_tokens or settings.CHAT_MAX_TOKENS,
            "temperature": temperature,
        },
    }
    # boto3 rejects toolConfig=None, so only include the key when tools are in play.
    if tool_config:
        kwargs["toolConfig"] = tool_config
    try:
        response = get_client().converse_stream(**kwargs)
        stream = response["stream"]
        try:
            yield from stream
        finally:
            stream.close()
    except ClientError as e:
        code = e.response["Error"]["Code"]
        raise LLMError(
            e.response["Error"]["Message"], code=code, retryable=code in RETRYABLE
        ) from e
    except BotoCoreError as e:
        raise LLMError(str(e), code=type(e).__name__, retryable=True) from e
