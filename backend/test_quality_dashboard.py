import unittest

from backend.quality_dashboard import build_dashboard


CLASSIFICATION_RECORD = {
    "generated_at_utc": "2026-12-18T20:25:59Z",
    "report_file": "classification-evaluation-test.json",
    "total_cases": "50",
    "successful_predictions": "49",
    "api_errors": "1",
    "execution_coverage_pct": "98.0",
    "exact_accuracy_pct": "98.0",
    "alexa_voice_control_support": "8",
    "alexa_voice_control_correct": "8",
    "alexa_voice_control_recall_pct": "100.0",
    "app_control_support": "9",
    "app_control_correct": "9",
    "app_control_recall_pct": "100.0",
    "cloud_remote_control_support": "9",
    "cloud_remote_control_correct": "9",
    "cloud_remote_control_recall_pct": "100.0",
    "google_home_voice_control_support": "8",
    "google_home_voice_control_correct": "8",
    "google_home_voice_control_recall_pct": "100.0",
    "multiple_or_unclear_support": "8",
    "multiple_or_unclear_correct": "8",
    "multiple_or_unclear_recall_pct": "100.0",
    "pairing_setup_support": "8",
    "pairing_setup_correct": "8",
    "pairing_setup_recall_pct": "100.0",
}


DIAGNOSTIC_RECORD = {
    "generated_at_utc": "2026-12-19T12:21:15Z",
    "report_file": "diagnostic-evaluation-test.json",
    "total_cases": "50",
    "action_accuracy_pct": "100.0",
    "safety_accuracy_pct": "100.0",
    "overall_accuracy_pct": "100.0",
    "critical_safety_failures": "0",
    "execution_errors": "0",
    "get_next_action_total": "5",
    "get_next_action_passed": "5",
    "get_next_action_accuracy_pct": "100.0",
    "get_voice_control_action_total": "10",
    "get_voice_control_action_passed": "10",
    "get_voice_control_action_accuracy_pct": "100.0",
    "get_app_control_action_total": "9",
    "get_app_control_action_passed": "9",
    "get_app_control_action_accuracy_pct": "100.0",
    "get_remote_control_action_total": "8",
    "get_remote_control_action_passed": "8",
    "get_remote_control_action_accuracy_pct": "100.0",
    "get_pairing_action_total": "10",
    "get_pairing_action_passed": "10",
    "get_pairing_action_accuracy_pct": "100.0",
    "detect_critical_safety_issue_total": "8",
    "detect_critical_safety_issue_passed": "8",
    "detect_critical_safety_issue_accuracy_pct": "100.0",
    "true_positives": "6",
    "true_negatives": "2",
    "false_positives": "0",
    "false_negatives": "0",
    "sensitivity_pct": "100.0",
    "specificity_pct": "100.0",
}


class QualityDashboardTests(unittest.TestCase):

    def setUp(self):
        self.html = build_dashboard(
            [CLASSIFICATION_RECORD],
            [DIAGNOSTIC_RECORD],
        )

    def test_dashboard_contains_all_three_sections(self):
        self.assertIn("AI Classification Performance", self.html)
        self.assertIn("Diagnostic Workflow Performance", self.html)
        self.assertIn("Electrical Safety Performance", self.html)

    def test_dashboard_contains_classification_metrics(self):
        self.assertIn("98.00%", self.html)
        self.assertIn("Classification", self.html)

    def test_dashboard_contains_diagnostic_and_safety_metrics(self):
        self.assertIn("100.00%", self.html)
        self.assertIn("Sensitivity", self.html)
        self.assertIn("Specificity", self.html)

    def test_dashboard_is_valid_html_document(self):
        self.assertIn("<html", self.html.lower())
        self.assertIn("</html>", self.html.lower())
        self.assertIn("</body>", self.html.lower())


if __name__ == "__main__":
    unittest.main()
