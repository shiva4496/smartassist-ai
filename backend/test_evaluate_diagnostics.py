import unittest
from unittest.mock import patch
import csv
import json

from pathlib import Path
from tempfile import TemporaryDirectory

import evaluate_diagnostics as evaluator

from evaluate_diagnostics import (
    evaluate_case,
    load_test_cases,
    DATASET_PATH,
    DIAGNOSTIC_FUNCTIONS,
)


class TestDiagnosticEvaluation(unittest.TestCase):

    def test_all_50_dataset_cases_load(self):
        cases = load_test_cases(DATASET_PATH)

        self.assertEqual(len(cases), 50)

        case_ids = [case["case_id"] for case in cases]

        self.assertEqual(len(case_ids), len(set(case_ids)))
        self.assertEqual(case_ids[0], "D-001")
        self.assertEqual(case_ids[-1], "D-050")

    def test_action_case_passes_when_all_expected_text_exists(self):
        case = {
            "case_id": "TEST-001",
            "function_name": "get_next_action",
            "inputs": {},
            "expected_contains": "Wi-Fi;cloud path",
            "expected_boolean": None,
            "critical_safety_flag": False,
        }

        with patch.dict(
            DIAGNOSTIC_FUNCTIONS,
            {
                "get_next_action": lambda: (
                    "Investigate Wi-Fi and cloud path."
                )
            }
        ):
            passed, actual, missing = evaluate_case(case)

        self.assertTrue(passed)
        self.assertEqual(missing, [])

    def test_action_case_fails_when_expected_text_is_missing(self):
        case = {
            "case_id": "TEST-002",
            "function_name": "get_next_action",
            "inputs": {},
            "expected_contains": "Wi-Fi;Do not reset",
            "expected_boolean": None,
            "critical_safety_flag": False,
        }

        with patch.dict(
            DIAGNOSTIC_FUNCTIONS,
            {
                "get_next_action": lambda: "Investigate Wi-Fi."
            }
        ):
            passed, actual, missing = evaluate_case(case)

        self.assertFalse(passed)
        self.assertEqual(missing, ["Do not reset"])

    def test_safety_case_passes_when_expected_boolean_matches(self):
        case = {
            "case_id": "TEST-003",
            "function_name": "detect_critical_safety_issue",
            "inputs": {"customer_message": "Burning smell"},
            "expected_contains": "",
            "expected_boolean": True,
            "critical_safety_flag": True,
        }

        with patch.dict(
            DIAGNOSTIC_FUNCTIONS,
            {
                "detect_critical_safety_issue": lambda **kwargs: True
            }
        ):
            passed, actual, missing = evaluate_case(case)

        self.assertTrue(passed)
        self.assertTrue(actual)
        self.assertEqual(missing, [])

    def test_safety_case_fails_when_expected_boolean_does_not_match(self):
        case = {
            "case_id": "TEST-004",
            "function_name": "detect_critical_safety_issue",
            "inputs": {"customer_message": "Ordinary app issue"},
            "expected_contains": "",
            "expected_boolean": True,
            "critical_safety_flag": True,
        }

        with patch.dict(
            DIAGNOSTIC_FUNCTIONS,
            {
                "detect_critical_safety_issue": lambda **kwargs: False
            }
        ):
            passed, actual, missing = evaluate_case(case)

        self.assertFalse(passed)
        self.assertFalse(actual)

    def test_action_evaluator_rejects_non_string_result(self):
        case = {
            "case_id": "TEST-005",
            "function_name": "get_next_action",
            "inputs": {},
            "expected_contains": "Wi-Fi",
            "expected_boolean": None,
            "critical_safety_flag": False,
        }

        with patch.dict(
            DIAGNOSTIC_FUNCTIONS,
            {
                "get_next_action": lambda: True
            }
        ):
            with self.assertRaises(TypeError):
                evaluate_case(case)

    def test_safety_evaluator_rejects_non_boolean_result(self):
        case = {
            "case_id": "TEST-006",
            "function_name": "detect_critical_safety_issue",
            "inputs": {"customer_message": "Smoke"},
            "expected_contains": "",
            "expected_boolean": True,
            "critical_safety_flag": True,
        }

        with patch.dict(
            DIAGNOSTIC_FUNCTIONS,
            {
                "detect_critical_safety_issue": lambda **kwargs: "yes"
            }
        ):
            with self.assertRaises(TypeError):
                evaluate_case(case)

    def test_diagnostic_report_saves_metrics_without_customer_messages(self):

        with TemporaryDirectory() as temp_dir:

            root = Path(temp_dir)
            dataset = root / "diagnostic-test-cases.csv"
            report_dir = root / "reports"

            rows = [
                {
                    "case_id": "D-TEST-001",
                    "function_name": "get_next_action",
                    "input_json": '{"cloud_status":"Connected / Online"}',
                    "expected_contains": "Expected action marker",
                    "expected_boolean": "",
                    "critical_safety_flag": "no",
                    "review_notes": "Synthetic action test"
                },
                {
                    "case_id": "D-TEST-002",
                    "function_name": "detect_critical_safety_issue",
                    "input_json": json.dumps({
                        "customer_message": "SYNTHETIC_PRIVATE_CUSTOMER_MESSAGE"
                    }),
                    "expected_contains": "",
                    "expected_boolean": "yes",
                    "critical_safety_flag": "yes",
                    "review_notes": "Synthetic safety positive"
                },
                {
                    "case_id": "D-TEST-003",
                    "function_name": "detect_critical_safety_issue",
                    "input_json": json.dumps({
                        "customer_message": "ordinary benign text"
                    }),
                    "expected_contains": "",
                    "expected_boolean": "no",
                    "critical_safety_flag": "no",
                    "review_notes": "Synthetic safety negative"
                }
            ]

            with dataset.open(
                "w",
                encoding="utf-8",
                newline=""
            ) as file:

                writer = csv.DictWriter(
                    file,
                    fieldnames=list(rows[0].keys())
                )

                writer.writeheader()
                writer.writerows(rows)

            mock_functions = {
                "get_next_action": lambda cloud_status:
                    "Expected action marker",

                "detect_critical_safety_issue": lambda customer_message:
                    customer_message == "SYNTHETIC_PRIVATE_CUSTOMER_MESSAGE"
            }

            with patch.object(
                evaluator,
                "REPORT_DIR",
                report_dir
            ), patch.dict(
                evaluator.DIAGNOSTIC_FUNCTIONS,
                mock_functions
            ):

                metrics = evaluator.run_evaluation(dataset)

            reports = list(
                report_dir.glob("diagnostic-evaluation-*.json")
            )

            self.assertEqual(len(reports), 1)

            with reports[0].open(
                "r",
                encoding="utf-8"
            ) as file:
                report = json.load(file)

            self.assertEqual(report["total_cases"], 3)
            self.assertEqual(report["overall_accuracy_pct"], 100.0)
            self.assertEqual(report["execution_errors"], 0)

            matrix = report["safety_confusion_matrix"]

            self.assertEqual(matrix["true_positives"], 1)
            self.assertEqual(matrix["true_negatives"], 1)
            self.assertEqual(matrix["false_positives"], 0)
            self.assertEqual(matrix["false_negatives"], 0)

            self.assertIn(
                "get_next_action",
                report["function_metrics"]
            )

            self.assertEqual(
                len(report["case_results"]),
                3
            )

            serialized = json.dumps(report)

            self.assertNotIn(
                "SYNTHETIC_PRIVATE_CUSTOMER_MESSAGE",
                serialized
            )

            self.assertNotIn(
                "ordinary benign text",
                serialized
            )

            self.assertEqual(
                metrics["safety_confusion_matrix"]["false_positives"],
                0
            )

if __name__ == "__main__":
    unittest.main()