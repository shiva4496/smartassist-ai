
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai

from classification_contract import (
    INTENT_SCHEMA,
    SYSTEM_INSTRUCTIONS,
    MAX_MESSAGE_LENGTH,
    IntentClassificationError,
    validate_classification,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = "gemini-3.5-flash-lite"


def classify_customer_message_gemini(message, client=None, model=None):
    """Classify a Sternet Smart support message using Gemini."""

    if not isinstance(message, str) or not message.strip():
        raise IntentClassificationError("Message cannot be empty.")

    if len(message) > MAX_MESSAGE_LENGTH:
        raise IntentClassificationError(
            f"Message cannot exceed {MAX_MESSAGE_LENGTH} characters."
        )

    selected_model = (
        model
        or os.getenv("GEMINI_MODEL")
        or DEFAULT_MODEL
    )

    if client is None:
        load_dotenv(PROJECT_ROOT / ".env")
        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise IntentClassificationError(
                "GEMINI_API_KEY is not configured."
            )

        try:
            client = genai.Client(api_key=api_key)
        except Exception as exc:
            raise IntentClassificationError(
                f"Could not initialize Gemini client: {exc}"
            ) from exc

    try:
        response = client.models.generate_content(
            model=selected_model,
            contents=message,
            config={
                "system_instruction": SYSTEM_INSTRUCTIONS,
                "response_mime_type": "application/json",
                "response_json_schema": INTENT_SCHEMA,
            },
        )
    except Exception as exc:
        raise IntentClassificationError(
            f"Gemini classification request failed: {exc}"
        ) from exc

    response_text = getattr(response, "text", None)

    if not response_text:
        raise IntentClassificationError(
            "Gemini returned an empty response."
        )

    try:
        result = json.loads(response_text)
    except (json.JSONDecodeError, TypeError) as exc:
        raise IntentClassificationError(
            "Gemini returned invalid JSON."
        ) from exc

    return validate_classification(result)
