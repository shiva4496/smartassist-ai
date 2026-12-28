import unittest
from unittest.mock import patch
import evaluate_classifier as evaluator
from evaluate_classifier import calculate_intent_analytics
import json
from tempfile import TemporaryDirectory
from pathlib import Path

from evaluate_classifier import (
    classify_with_retry,
    get_retry_delay_seconds,
    wait_for_gemini_request_slot
)

from classification_contract import IntentClassificationError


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

class TestClassificationAnalytics(unittest.TestCase):

    def setUp(self):
        self.cases = [
            {
                "case_id": "CI-001",
                "expected_intent": "app_control"
            },
            {
                "case_id": "CI-002",
                "expected_intent": "alexa_voice_control"
            },
            {
                "case_id": "CI-003",
                "expected_intent": "app_control"
            },
        ]

    def test_per_intent_recall_and_confusion_matrix(self):
        predictions = {
            "CI-001": {"intent": "app_control"},
            "CI-002": {"intent": "alexa_voice_control"},
            "CI-003": {"intent": "app_control"},
        }

        result = calculate_intent_analytics(
            self.cases,
            predictions
        )

        self.assertEqual(
            result["overall_accuracy_pct"],
            100.0
        )

        self.assertEqual(
            result["per_intent"]["app_control"]["recall_pct"],
            100.0
        )

    def test_incorrect_classification_is_counted(self):
        predictions = {
            "CI-001": {"intent": "alexa_voice_control"},
            "CI-002": {"intent": "alexa_voice_control"},
            "CI-003": {"intent": "app_control"},
        }

        result = calculate_intent_analytics(
            self.cases,
            predictions
        )

        self.assertEqual(
            result["overall_accuracy_pct"],
            66.67
        )

        self.assertEqual(
            result["confusion_matrix"]["app_control"][
                "alexa_voice_control"
            ],
            1
        )

    def test_api_error_counts_as_incorrect_prediction(self):
        predictions = {
            "CI-001": None,
            "CI-002": {"intent": "alexa_voice_control"},
            "CI-003": {"intent": "app_control"},
        }

        result = calculate_intent_analytics(
            self.cases,
            predictions
        )

        self.assertEqual(
            result["overall_accuracy_pct"],
            66.67
        )

        self.assertEqual(
            result["confusion_matrix"]["app_control"]["API_ERROR"],
            1
        )

    def test_classification_report_is_saved_without_customer_messages(self):
        cases = [
            {
                "case_id": "CI-001",
                "customer_message": "Private customer complaint example",
                "expected_intent": "app_control",
                "expected_channels": {"app_control"},
                "expected_clarification": False,
            },
            {
                "case_id": "CI-002",
                "customer_message": "Another private complaint",
                "expected_intent": "alexa_voice_control",
                "expected_channels": {"alexa_voice_control"},
                "expected_clarification": False,
            },
        ]

        predictions = {
            "CI-001": {
                "intent": "app_control",
                "matched_channels": ["app_control"],
                "needs_clarification": False,
            },
            "CI-002": None,
        }

        analytics = calculate_intent_analytics(
            cases,
            predictions
        )

        with TemporaryDirectory() as temp_dir:

            with patch.object(
                evaluator,
                "PROJECT_ROOT",
                Path(temp_dir)
            ):
                report_path = evaluator.save_classification_report(
                    cases,
                    predictions,
                    analytics,
                    successful_predictions=1,
                    api_errors=1,
                )

                with report_path.open(
                    "r",
                    encoding="utf-8"
                ) as file:
                    report = json.load(file)

            self.assertTrue(report_path.exists())
            self.assertEqual(report["total_cases"], 2)
            self.assertEqual(report["api_errors"], 1)
            self.assertEqual(report["execution_coverage_pct"], 50.0)
            self.assertEqual(report["exact_accuracy_pct"], 50.0)

            self.assertEqual(
                report["case_results"][0]["status"],
                "success"
            )

            self.assertEqual(
                report["case_results"][1]["status"],
                "error"
            )

            self.assertNotIn(
                "customer_message",
                str(report)
            )

            self.assertNotIn(
                "Private customer complaint example",
                str(report)
            )

if __name__ == "__main__":
    unittest.main()