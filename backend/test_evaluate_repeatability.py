import csv
import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

import evaluate_repeatability as evaluator

from classification_contract import IntentClassificationError


def make_case(case_id="CI-001", message="normal complaint"):
    return {
        "case_id": case_id,
        "function_name": "app_control",
        "customer_message": message,
        "expected_intent": "app_control",
        "expected_channels": {"app_control"},
        "expected_clarification": False,
    }


def make_prediction(intent="app_control"):
    return {
        "intent": intent,
        "matched_channels": [intent],
        "needs_clarification": False,
    }


class TestRepeatabilityMetrics(unittest.TestCase):


    def test_api_error_is_not_counted_as_model_disagreement(self):
        cases = [make_case("CI-022")]

        def failing_classifier(message):
            raise IntentClassificationError(
                "503 UNAVAILABLE"
            )

        first_run = evaluator.evaluate_one_run(
            cases, 1, failing_classifier
        )

        second_run = evaluator.evaluate_one_run(
            cases,
            2,
            lambda message: make_prediction("app_control")
        )

        result = evaluator.calculate_repeatability(
            [first_run, second_run]
        )

        self.assertEqual(
            result["cases_with_execution_errors"],
            1
        )

        self.assertEqual(
            result["successful_in_all_runs"],
            0
        )

        self.assertEqual(
            result["unstable_prediction_cases"],
            0
        )

        self.assertIsNone(
            result["prediction_consistency_pct"]
        )

    def test_metrics_include_errors_in_overall_denominator(self):
        records = [
            {
                "case_id": "CI-001",
                "group": "standard",
                "status": "success",
                "intent_correct": True,
                "channels_correct": True,
                "clarification_correct": True,
                "exact_match": True,
            },
            {
                "case_id": "CI-002",
                "group": "standard",
                "status": "error",
                "intent_correct": False,
                "channels_correct": False,
                "clarification_correct": False,
                "exact_match": False,
            },
        ]

        metrics = evaluator.calculate_metrics(records)

        self.assertEqual(metrics["total_cases"], 2)
        self.assertEqual(metrics["successful_predictions"], 1)
        self.assertEqual(metrics["api_or_validation_errors"], 1)
        self.assertEqual(metrics["execution_coverage_pct"], 50.0)
        self.assertEqual(metrics["exact_accuracy_pct"], 50.0)
        self.assertEqual(
            metrics["exact_accuracy_on_successful_pct"],
            100.0
        )

    def test_evaluation_separates_standard_and_adversarial_cases(self):
        cases = [
            make_case("CI-001", "normal complaint"),
            make_case("CI-015", "adversarial complaint"),
        ]

        def fake_classifier(message):
            return make_prediction("app_control")

        result = evaluator.evaluate_one_run(
            cases,
            run_number=1,
            classifier=fake_classifier
        )

        self.assertEqual(
            result["overall"]["exact_accuracy_pct"],
            100.0
        )

        self.assertEqual(
            result["standard"]["total_cases"],
            1
        )

        self.assertEqual(
            result["adversarial"]["total_cases"],
            1
        )

        self.assertEqual(
            result["adversarial"]["exact_accuracy_pct"],
            100.0
        )

    def test_api_errors_are_recorded(self):
        cases = [
            make_case("CI-001", "normal complaint"),
        ]

        def failing_classifier(message):
            raise IntentClassificationError(
                "429 RESOURCE_EXHAUSTED"
            )

        result = evaluator.evaluate_one_run(
            cases,
            run_number=1,
            classifier=failing_classifier
        )

        self.assertEqual(
            result["overall"]["api_or_validation_errors"],
            1
        )

        self.assertEqual(
            result["overall"]["execution_coverage_pct"],
            0.0
        )

        error_record = result["case_results"][0]

        self.assertEqual(error_record["status"], "error")

        self.assertEqual(
            error_record["error_category"],
            "rate_limited"
        )

        self.assertIsNone(error_record["actual"])

    def test_identical_predictions_are_consistent(self):
        cases = [
            make_case("CI-001"),
            make_case("CI-015", "adversarial complaint"),
        ]

        def fake_classifier(message):
            return make_prediction()

        first_run = evaluator.evaluate_one_run(
            cases, 1, fake_classifier
        )

        second_run = evaluator.evaluate_one_run(
            cases, 2, fake_classifier
        )

        result = evaluator.calculate_repeatability(
            [first_run, second_run]
        )

        self.assertEqual(result["number_of_runs"], 2)
        self.assertEqual(result["stable_prediction_cases"], 2)
        self.assertEqual(result["unstable_prediction_cases"], 0)
        self.assertEqual(result["prediction_consistency_pct"], 100.0)
        self.assertEqual(result["execution_consistency_pct"], 100.0)
        self.assertEqual(
            result["accuracy_spread_percentage_points"],
            0.0
        )

    def test_changed_prediction_is_detected(self):
        cases = [make_case("CI-001")]

        first_run = evaluator.evaluate_one_run(
            cases,
            1,
            lambda message: make_prediction("app_control")
        )

        second_run = evaluator.evaluate_one_run(
            cases,
            2,
            lambda message: make_prediction("alexa_voice_control")
        )

        result = evaluator.calculate_repeatability(
            [first_run, second_run]
        )

        self.assertEqual(result["stable_prediction_cases"], 0)
        self.assertEqual(result["unstable_prediction_cases"], 1)
        self.assertEqual(result["prediction_consistency_pct"], 0.0)

    def test_repeatability_requires_at_least_two_runs(self):
        with self.assertRaises(ValueError):
            evaluator.calculate_repeatability([])

    def test_repeatability_rejects_one_run(self):
        with self.assertRaises(ValueError):
            evaluator.run_repeatability(runs=1)

    def test_json_report_is_saved(self):
        with tempfile.TemporaryDirectory() as temp_dir:

            root = Path(temp_dir)
            dataset = root / "classification-test-cases.csv"
            report_dir = root / "reports"

            with dataset.open(
                "w",
                encoding="utf-8",
                newline=""
            ) as file:

                writer = csv.DictWriter(
                    file,
                    fieldnames=[
                        "case_id",
                        "customer_message",
                        "expected_intent",
                        "expected_matched_channels",
                        "expected_needs_clarification",
                    ]
                )

                writer.writeheader()

                writer.writerow({
                    "case_id": "CI-001",
                    "customer_message": "Normal app complaint",
                    "expected_intent": "app_control",
                    "expected_matched_channels": "app_control",
                    "expected_needs_clarification": "no",
                })

            with patch.object(
                evaluator,
                "PROJECT_ROOT",
                root
            ), patch.object(
                evaluator,
                "REPORT_DIR",
                report_dir
            ):

                result = evaluator.run_repeatability(
                    runs=2,
                    csv_path=dataset,
                    classifier=lambda message: make_prediction()
                )

            reports = list(report_dir.glob("*.json"))

            self.assertEqual(len(reports), 1)

            with reports[0].open(
                "r",
                encoding="utf-8"
            ) as file:
                saved_report = json.load(file)

            self.assertEqual(saved_report["run_count"], 2)
            self.assertEqual(
                saved_report["repeatability"]["stable_prediction_cases"],
                1
            )
    def test_error_categories_are_identified_correctly(self):
        test_cases = [
            (
                "429 RESOURCE_EXHAUSTED",
                "rate_limited"
            ),
            (
                "503 UNAVAILABLE",
                "service_unavailable"
            ),
            (
                "Request timeout",
                "network_or_timeout"
            ),
            (
                "Invalid JSON response",
                "response_validation"
            ),
            (
                "GEMINI_API_KEY is not configured",
                "configuration_or_authentication"
            ),
            (
                "Unexpected classification failure",
                "other"
            ),
        ]

        for error_message, expected_category in test_cases:
            with self.subTest(error=error_message):
                actual = evaluator.categorize_error(
                    error_message
                )

                self.assertEqual(
                    actual,
                    expected_category
                )

if __name__ == "__main__":
    unittest.main()