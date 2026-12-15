import unittest
from unittest.mock import patch

from evaluate_diagnostics import (
    evaluate_case,
    load_test_cases,
    DATASET_PATH,
    DIAGNOSTIC_FUNCTIONS,
)


class TestDiagnosticEvaluation(unittest.TestCase):

    def test_all_23_dataset_cases_load(self):
        cases = load_test_cases(DATASET_PATH)

        self.assertEqual(len(cases), 23)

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


if __name__ == "__main__":
    unittest.main()