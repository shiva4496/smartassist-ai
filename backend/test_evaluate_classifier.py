import unittest
from unittest.mock import patch
import evaluate_classifier as evaluator

from evaluate_classifier import (
    classify_with_retry,
    get_retry_delay_seconds,
    wait_for_gemini_request_slot
)

from intent_classifier import IntentClassificationError


class TestEvaluationRetry(unittest.TestCase):

    def setUp(self):
        self.pacing_patch = patch(
            "evaluate_classifier.wait_for_gemini_request_slot"
        )
        self.pacing_patch.start()
        self.addCleanup(self.pacing_patch.stop)

    def test_503_error_retries_and_then_succeeds(self):
        expected_result = {
            "intent": "alexa_voice_control",
            "confidence": "high"
        }

        temporary_error = IntentClassificationError(
            "Gemini classification request failed: 503 UNAVAILABLE"
        )

        with patch(
            "evaluate_classifier.classify_customer_message_gemini",
            side_effect=[temporary_error, expected_result]
        ) as classifier, patch(
            "evaluate_classifier.time.sleep"
        ) as sleep:

            result = classify_with_retry("Alexa cannot control my light.")

        self.assertEqual(result, expected_result)
        self.assertEqual(classifier.call_count, 2)
        sleep.assert_called_once_with(3)

    def test_non_503_error_is_not_retried(self):
        error = IntentClassificationError(
            "Gemini returned invalid JSON."
        )

        with patch(
            "evaluate_classifier.classify_customer_message_gemini",
            side_effect=error
        ) as classifier, patch(
            "evaluate_classifier.time.sleep"
        ) as sleep:

            with self.assertRaises(IntentClassificationError):
                classify_with_retry("My light is not working.")

        classifier.assert_called_once()
        sleep.assert_not_called()

    def test_retry_stops_after_maximum_attempts(self):
        error = IntentClassificationError(
            "Gemini classification request failed: 503 UNAVAILABLE"
        )

        with patch(
            "evaluate_classifier.classify_customer_message_gemini",
            side_effect=error
        ) as classifier, patch(
            "evaluate_classifier.time.sleep"
        ) as sleep:

            with self.assertRaises(IntentClassificationError):
                classify_with_retry("Alexa cannot control my light.")

        self.assertEqual(classifier.call_count, 2)
        sleep.assert_called_once_with(3)

    def test_retry_delay_extracts_seconds_format(self):
        message = "Please retry in 57.09s."

        delay = get_retry_delay_seconds(message)

        self.assertAlmostEqual(delay, 57.09)

    def test_retry_delay_extracts_retry_delay_field(self):
        message = "retryDelay: '57s'"

        delay = get_retry_delay_seconds(message)

        self.assertEqual(delay, 57.0)

    def test_429_error_retries_using_server_delay(self):
        error = IntentClassificationError(
            "429 RESOURCE_EXHAUSTED. Please retry in 57s."
        )

        expected_result = {
            "intent": "alexa_voice_control"
        }

        with patch(
            "evaluate_classifier.classify_customer_message_gemini",
            side_effect=[error, expected_result]
        ) as classifier, patch(
            "evaluate_classifier.time.sleep"
        ) as sleep:

            result = classify_with_retry(
                "Alexa cannot control my light."
            )

        self.assertEqual(result, expected_result)
        self.assertEqual(classifier.call_count, 2)
        sleep.assert_called_once_with(58.0)

    def test_429_without_retry_delay_is_not_retried(self):
        error = IntentClassificationError(
            "429 RESOURCE_EXHAUSTED"
        )

        with patch(
            "evaluate_classifier.classify_customer_message_gemini",
            side_effect=error
        ) as classifier, patch(
            "evaluate_classifier.time.sleep"
        ) as sleep:

            with self.assertRaises(IntentClassificationError):
                classify_with_retry(
                    "Alexa cannot control my light."
                )

        classifier.assert_called_once()
        sleep.assert_not_called()

class TestRequestPacing(unittest.TestCase):

    def test_request_spacing_enforces_six_second_interval(self):
        with patch.object(
            evaluator,
            "_last_request_started_at",
            None
        ), patch.object(
            evaluator.time,
            "monotonic",
            side_effect=[100.0, 100.0, 102.0, 108.0]
        ), patch.object(
            evaluator.time,
            "sleep"
        ) as sleep:

            evaluator.wait_for_gemini_request_slot()
            evaluator.wait_for_gemini_request_slot()

        sleep.assert_called_once_with(4.0)


if __name__ == "__main__":
    unittest.main()