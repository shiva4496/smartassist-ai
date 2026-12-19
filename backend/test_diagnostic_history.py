
import csv
import json
import unittest

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

import diagnostic_history as history


def make_report(timestamp, accuracy=100.0):
    return {
        "generated_at_utc": timestamp,
        "total_cases": 50,
        "action_accuracy_pct": accuracy,
        "safety_accuracy_pct": 100.0,
        "overall_accuracy_pct": accuracy,
        "critical_safety_failures": 0,
        "execution_errors": 0,
        "function_metrics": {
            "get_app_control_action": {
                "total": 9,
                "passed": 9,
                "errors": 0
            },
            "detect_critical_safety_issue": {
                "total": 8,
                "passed": 8,
                "errors": 0
            }
        },
        "safety_confusion_matrix": {
            "true_positives": 6,
            "true_negatives": 2,
            "false_positives": 0,
            "false_negatives": 0,
            "sensitivity_pct": 100.0,
            "specificity_pct": 100.0
        }
    }


def write_report(directory, filename, report):
    path = Path(directory) / filename

    with path.open("w", encoding="utf-8") as file:
        json.dump(report, file)

    return path


class TestDiagnosticHistory(unittest.TestCase):

    def test_reports_are_loaded_in_chronological_order(self):
        with TemporaryDirectory() as temp_dir:

            write_report(
                temp_dir,
                "diagnostic-evaluation-second.json",
                make_report("2026-12-20T10:00:00+00:00")
            )

            write_report(
                temp_dir,
                "diagnostic-evaluation-first.json",
                make_report("2026-12-19T10:00:00+00:00")
            )

            reports = history.load_historical_reports(
                Path(temp_dir)
            )

            self.assertEqual(len(reports), 2)

            self.assertEqual(
                reports[0]["report"]["generated_at_utc"],
                "2026-12-19T10:00:00+00:00"
            )

    def test_missing_report_directory_is_rejected(self):
        with self.assertRaises(FileNotFoundError):
            history.load_historical_reports(
                Path("nonexistent-diagnostic-directory")
            )

    def test_empty_report_directory_is_rejected(self):
        with TemporaryDirectory() as temp_dir:
            with self.assertRaises(ValueError):
                history.load_historical_reports(
                    Path(temp_dir)
                )

    def test_invalid_report_structure_is_rejected(self):
        with TemporaryDirectory() as temp_dir:

            write_report(
                temp_dir,
                "diagnostic-evaluation-invalid.json",
                {"total_cases": 50}
            )

            with self.assertRaises(ValueError):
                history.load_historical_reports(
                    Path(temp_dir)
                )

    def test_history_records_include_function_metrics(self):
        reports = [
            {
                "report_file": "test-report.json",
                "report": make_report(
                    "2026-12-19T10:00:00+00:00"
                )
            }
        ]

        records = history.build_history_records(reports)

        self.assertEqual(len(records), 1)

        record = records[0]

        self.assertEqual(record["total_cases"], 50)
        self.assertEqual(record["overall_accuracy_pct"], 100.0)

        self.assertEqual(
            record["get_app_control_action_accuracy_pct"],
            100.0
        )

        self.assertEqual(record["true_positives"], 6)
        self.assertEqual(record["true_negatives"], 2)
        self.assertEqual(record["false_positives"], 0)
        self.assertEqual(record["false_negatives"], 0)

    def test_history_csv_is_saved_correctly(self):
        records = [
            {
                "generated_at_utc": "2026-12-19T10:00:00+00:00",
                "report_file": "test-report.json",
                "total_cases": 50,
                "overall_accuracy_pct": 100.0,
                "sensitivity_pct": 100.0
            }
        ]

        with TemporaryDirectory() as temp_dir:

            output_path = (
                Path(temp_dir) / "reports" / "history.csv"
            )

            saved_path = history.save_history_csv(
                records,
                output_path
            )

            self.assertTrue(saved_path.exists())

            with saved_path.open(
                encoding="utf-8",
                newline=""
            ) as file:
                saved_records = list(csv.DictReader(file))

            self.assertEqual(len(saved_records), 1)

            self.assertEqual(
                saved_records[0]["overall_accuracy_pct"],
                "100.0"
            )

    def test_first_evaluation_establishes_baseline(self):
        records = [
            {
                "generated_at_utc": "2026-12-19T10:00:00+00:00",
                "total_cases": 50,
                "overall_accuracy_pct": 100.0,
                "sensitivity_pct": 100.0,
                "specificity_pct": 100.0,
                "critical_safety_failures": 0,
                "execution_errors": 0
            }
        ]

        output = StringIO()

        with redirect_stdout(output):
            history.print_history(records)

        self.assertIn(
            "Diagnostic baseline established",
            output.getvalue()
        )

    def test_accuracy_improvement_is_detected(self):
        records = [
            {
                "generated_at_utc": "2026-12-19T10:00:00+00:00",
                "total_cases": 50,
                "overall_accuracy_pct": 96.0,
                "sensitivity_pct": 90.0,
                "specificity_pct": 100.0,
                "critical_safety_failures": 1,
                "execution_errors": 0
            },
            {
                "generated_at_utc": "2026-12-20T10:00:00+00:00",
                "total_cases": 50,
                "overall_accuracy_pct": 100.0,
                "sensitivity_pct": 100.0,
                "specificity_pct": 100.0,
                "critical_safety_failures": 0,
                "execution_errors": 0
            }
        ]

        output = StringIO()

        with redirect_stdout(output):
            history.print_history(records)

        self.assertIn("Improving", output.getvalue())
        self.assertIn("4.0", output.getvalue())


if __name__ == "__main__":
    unittest.main()
