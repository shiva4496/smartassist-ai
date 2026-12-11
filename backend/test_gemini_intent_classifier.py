
import os
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from gemini_intent_classifier import (
    classify_customer_message_gemini,
    IntentClassificationError,
)


VALID_RESULT = {
    "intent": "app_control",
    "matched_channels": ["app_control"],
    "confidence": "high",
    "needs_clarification": False,
    "clarifying_question": "",
    "reason": "The customer cannot control the device in the app."
}


class FakeModels:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.last_request = None

    def generate_content(self, **kwargs):
        self.last_request = kwargs

        if self.error:
            raise self.error

        return self.response


class FakeClient:
    def __init__(self, response=None, error=None):
        self.models = FakeModels(response, error)


class TestGeminiIntentClassifier(unittest.TestCase):

    def test_valid_classification(self):
        client = FakeClient(
            response=SimpleNamespace(
                text=__import__("json").dumps(VALID_RESULT)
            )
        )

        result = classify_customer_message_gemini(
            "My device card is disabled",
            client=client
        )

        self.assertEqual(result, VALID_RESULT)

    def test_uses_structured_json_schema(self):
        client = FakeClient(
            response=SimpleNamespace(
                text=__import__("json").dumps(VALID_RESULT)
            )
        )

        classify_customer_message_gemini(
            "My device card is disabled",
            client=client
        )

        request = client.models.last_request

        self.assertEqual(
            request["config"]["response_mime_type"],
            "application/json"
        )
        self.assertIn(
            "response_json_schema",
            request["config"]
        )

    def test_uses_expected_model(self):
        client = FakeClient(
            response=SimpleNamespace(
                text=__import__("json").dumps(VALID_RESULT)
            )
        )

        classify_customer_message_gemini(
            "My device card is disabled",
            client=client
        )

        self.assertEqual(
            client.models.last_request["model"],
            "gemini-3.5-flash-lite"
        )

    def test_rejects_empty_message(self):
        with self.assertRaises(IntentClassificationError):
            classify_customer_message_gemini("")

    def test_rejects_overlong_message(self):
        with self.assertRaises(IntentClassificationError):
            classify_customer_message_gemini("A" * 1001)

    def test_rejects_invalid_json(self):
        client = FakeClient(
            response=SimpleNamespace(text="not valid JSON")
        )

        with self.assertRaises(IntentClassificationError):
            classify_customer_message_gemini(
                "My device card is disabled",
                client=client
            )

    def test_rejects_empty_response(self):
        client = FakeClient(
            response=SimpleNamespace(text="")
        )

        with self.assertRaises(IntentClassificationError):
            classify_customer_message_gemini(
                "My device card is disabled",
                client=client
            )

    def test_wraps_api_errors(self):
        client = FakeClient(error=RuntimeError("Test API error"))

        with self.assertRaises(IntentClassificationError):
            classify_customer_message_gemini(
                "My device card is disabled",
                client=client
            )

    def test_missing_api_key(self):
        with patch.dict(os.environ, {}, clear=True):
            with patch(
                "gemini_intent_classifier.load_dotenv"
            ):
                with self.assertRaises(IntentClassificationError):
                    classify_customer_message_gemini(
                        "My device card is disabled"
                    )


if __name__ == "__main__":
    unittest.main()
