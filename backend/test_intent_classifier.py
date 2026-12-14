
import json
import os
import unittest

from unittest.mock import patch

from intent_classifier import (
    classify_customer_message,
    IntentClassificationError,
    validate_classification,
    SYSTEM_INSTRUCTIONS
)


class FakeResponse:
    def __init__(self, output_text, status="completed"):
        self.output_text = output_text
        self.status = status


class FakeResponses:
    def __init__(self, response):
        self.response = response
        self.last_request = None

    def create(self, **kwargs):
        self.last_request = kwargs
        return self.response


class FakeClient:
    def __init__(self, result=None, status="completed"):
        self.responses = FakeResponses(
            FakeResponse(json.dumps(result), status)
            if isinstance(result, dict)
            else FakeResponse(result, status)
        )


def make_result(
    intent,
    channels,
    confidence="high",
    needs_clarification=False,
    question=""
):
    return {
        "intent": intent,
        "matched_channels": channels,
        "confidence": confidence,
        "needs_clarification": needs_clarification,
        "clarifying_question": question,
        "reason": "The complaint matches the selected category."
    }


class TestSmartAssistIntentClassifier(unittest.TestCase):

    def test_identifies_app_control_complaint(self):
        result = make_result(
            "app_control",
            ["app_control"]
        )

        client = FakeClient(result)

        classification = classify_customer_message(
            "My device card is disabled.",
            client=client
        )

        self.assertEqual(classification["intent"], "app_control")

    def test_identifies_cloud_remote_complaint(self):
        result = make_result(
            "cloud_remote_control",
            ["cloud_remote_control"]
        )

        client = FakeClient(result)

        classification = classify_customer_message(
            "My light works at home but not when I am outside.",
            client=client
        )

        self.assertEqual(
            classification["intent"],
            "cloud_remote_control"
        )

    def test_identifies_alexa_complaint(self):
        result = make_result(
            "alexa_voice_control",
            ["alexa_voice_control"]
        )

        classification = classify_customer_message(
            "Alexa is not turning on my light.",
            client=FakeClient(result)
        )

        self.assertEqual(
            classification["intent"],
            "alexa_voice_control"
        )

    def test_identifies_google_home_complaint(self):
        result = make_result(
            "google_home_voice_control",
            ["google_home_voice_control"]
        )

        classification = classify_customer_message(
            "Google Home cannot control my bulb.",
            client=FakeClient(result)
        )

        self.assertEqual(
            classification["intent"],
            "google_home_voice_control"
        )

    def test_identifies_pairing_complaint(self):
        result = make_result(
            "pairing_setup",
            ["pairing_setup"]
        )

        classification = classify_customer_message(
            "I cannot pair my new smart light.",
            client=FakeClient(result)
        )

        self.assertEqual(
            classification["intent"],
            "pairing_setup"
        )

    def test_multiple_channels_require_clarification(self):
        result = make_result(
            "multiple_or_unclear",
            ["app_control", "alexa_voice_control"],
            confidence="high",
            needs_clarification=True,
            question="Are both app control and Alexa control failing?"
        )

        classification = classify_customer_message(
            "The app and Alexa both stopped working.",
            client=FakeClient(result)
        )

        self.assertEqual(
            classification["intent"],
            "multiple_or_unclear"
        )
        self.assertTrue(classification["needs_clarification"])

    def test_ambiguous_complaint_requires_clarification(self):
        result = make_result(
            "multiple_or_unclear",
            [],
            confidence="low",
            needs_clarification=True,
            question="Are you having trouble with the app, remote control or voice commands?"
        )

        classification = classify_customer_message(
            "My light is not working properly.",
            client=FakeClient(result)
        )

        self.assertTrue(classification["needs_clarification"])
        self.assertTrue(
            classification["clarifying_question"]
        )

    def test_empty_customer_message_is_rejected(self):
        with self.assertRaises(ValueError):
            classify_customer_message("   ", client=FakeClient({}))

    def test_oversized_message_is_rejected(self):
        with self.assertRaises(ValueError):
            classify_customer_message(
                "x" * 1001,
                client=FakeClient({})
            )

    def test_invalid_intent_is_rejected(self):
        result = make_result(
            "hardware_repair",
            []
        )

        with self.assertRaises(IntentClassificationError):
            classify_customer_message(
                "My light is broken.",
                client=FakeClient(result)
            )

    def test_incomplete_model_response_is_rejected(self):
        result = make_result(
            "app_control",
            ["app_control"]
        )

        client = FakeClient(result, status="incomplete")

        with self.assertRaises(IntentClassificationError):
            classify_customer_message(
                "My app cannot control my device.",
                client=client
            )

    def test_request_uses_structured_json_schema(self):
        result = make_result(
            "pairing_setup",
            ["pairing_setup"]
        )

        client = FakeClient(result)

        classify_customer_message(
            "I cannot pair my light.",
            client=client
        )

        request_format = client.responses.last_request["text"]["format"]

        self.assertEqual(request_format["type"], "json_schema")
        self.assertTrue(request_format["strict"])
        self.assertEqual(
            request_format["name"],
            "smartassist_intent"
        )

    def test_missing_api_key_is_handled(self):
        with patch("intent_classifier.load_dotenv"):
            with patch.dict(os.environ, {}, clear=True):
                with self.assertRaises(IntentClassificationError):
                    classify_customer_message(
                        "My light is not working."
                    )

    def test_duplicate_matched_channels_are_rejected(self):
        result = make_result(
            "app_control",
            ["app_control", "app_control"]
        )

        with self.assertRaises(IntentClassificationError):
            validate_classification(result)

    def test_intent_must_match_its_channel(self):
        result = make_result(
            "app_control",
            ["alexa_voice_control"]
        )

        with self.assertRaises(IntentClassificationError):
            validate_classification(result)

    def test_multiple_channels_require_multiple_or_unclear_intent(self):
        result = make_result(
            "app_control",
            ["app_control", "alexa_voice_control"],
            needs_clarification=True,
            question="Are both channels affected?"
        )

        with self.assertRaises(IntentClassificationError):
            validate_classification(result)

    def test_multiple_or_unclear_rejects_single_matched_channel(self):
        result = make_result(
            "multiple_or_unclear",
            ["app_control"],
            needs_clarification=True,
            question="Which control method is failing?"
        )

        with self.assertRaises(IntentClassificationError):
            validate_classification(result)

    def test_clarifying_question_must_be_empty_when_not_required(self):
        result = make_result(
            "app_control",
            ["app_control"],
            needs_clarification=False,
            question="Is the app control failing?"
        )

        with self.assertRaises(IntentClassificationError):
            validate_classification(result)

    def test_system_instructions_define_single_channel_rules(self):
        normalized_instructions = " ".join(
            SYSTEM_INSTRUCTIONS.split()
        )

        self.assertIn(
            "If exactly one supported control channel is affected",
            normalized_instructions
        )

        self.assertIn(
            "matched_channels must contain exactly that one channel.",
            normalized_instructions
        )

    def test_system_instructions_define_multiple_channel_rules(self):
        self.assertIn(
            "If two or more different supported control channels",
            SYSTEM_INSTRUCTIONS
        )

        self.assertIn(
            "needs_clarification must be true",
            SYSTEM_INSTRUCTIONS
        )

        self.assertIn(
            "leave matched_channels empty",
            SYSTEM_INSTRUCTIONS
        )

if __name__ == "__main__":
    unittest.main()
