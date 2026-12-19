
import csv
import json
import unittest

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

import evaluation_history as history


def make_report(timestamp, accuracy=98.0):
    return {
        "generated_at_utc": timestamp,
        "total_cases": 50,
        "successful_predictions": 49,
        "api_errors": 1,
        "execution_coverage_pct": 98.0,
        "exact_accuracy_pct": accuracy,
        "intent_analytics": {
            "per_intent": {
                "app_control": {
                    "support": 9,
                    "correct": 9,
                    "recall_pct": 100.0
                },
                "alexa_voice_control": {
                    "support": 8,
                    "correct": 8,
                    "recall_pct": 100.0
                }
            }
        }
    }


def write_report(directory, filename, report):
    path = Path(directory) / filename

    with path.open("w", encoding="utf-8") as file:
        json.dump(report, file)

    return path


class TestEvaluationHistory(unittest.TestCase):

    def test_historical_reports_are_loaded_in_date_order(self):

        with TemporaryDirectory() as temp_dir:

            write_report(
                temp_dir,
                "classification-evaluation-second.json",
                make_report("2026-12-19T10:00:00+00:00")
            )

            write_report(
                temp_dir,
                "classification-evaluation-first.json",
                make_report("2026-12-18T10:00:00+00:00")
            )

            reports = history.load_historical_reports(
                Path(temp_dir)
            )

            self.assertEqual(len(reports), 2)

            self.assertEqual(
                reports[0]["report"]["generated_at_utc"],
                "2026-12-18T10:00:00+00:00"
            )

    def test_missing_report_directory_is_rejected(self):

        with self.assertRaises(FileNotFoundError):
            history.load_historical_reports(
                Path("nonexistent-evaluation-directory")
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
                "classification-evaluation-invalid.json",
                {"total_cases": 50}
            )

            with self.assertRaises(ValueError):
                history.load_historical_reports(
                    Path(temp_dir)
                )

    def test_history_records_include_per_intent_metrics(self):

        reports = [
            {
                "report_file": "test-report.json",
                "report": make_report(
                    "2026-12-18T10:00:00+00:00"
                )
            }
        ]

        records = history.build_history_records(reports)

        self.assertEqual(len(records), 1)

        record = records[0]

        self.assertEqual(record["total_cases"], 50)
        self.assertEqual(record["exact_accuracy_pct"], 98.0)

        self.assertEqual(
            record["app_control_recall_pct"],
            100.0
        )

        self.assertEqual(
            record["alexa_voice_control_support"],
            8
        )

    def test_history_csv_is_saved_correctly(self):

        records = [
            {
                "generated_at_utc": "2026-12-18T10:00:00+00:00",
                "report_file": "test-report.json",
                "total_cases": 50,
                "exact_accuracy_pct": 98.0,
                "app_control_recall_pct": 100.0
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
                saved_records[0]["exact_accuracy_pct"],
                "98.0"
            )

    def test_first_evaluation_shows_baseline_message(self):

        records = [
            {
                "generated_at_utc": "2026-12-18T10:00:00+00:00",
                "total_cases": 50,
                "exact_accuracy_pct": 98.0,
                "execution_coverage_pct": 98.0,
                "api_errors": 1
            }
        ]

        output = StringIO()

        with redirect_stdout(output):
            history.print_history(records)

        self.assertIn(
            "Baseline established",
            output.getvalue()
        )

    def test_accuracy_improvement_is_detected(self):

        records = [
            {
                "generated_at_utc": "2026-12-18T10:00:00+00:00",
                "total_cases": 50,
                "exact_accuracy_pct": 98.0,
                "execution_coverage_pct": 98.0,
                "api_errors": 1
            },
            {
                "generated_at_utc": "2026-12-19T10:00:00+00:00",
                "total_cases": 50,
                "exact_accuracy_pct": 100.0,
                "execution_coverage_pct": 100.0,
                "api_errors": 0
            }
        ]

        output = StringIO()

        with redirect_stdout(output):
            history.print_history(records)

        self.assertIn("Improving", output.getvalue())
        self.assertIn("2.0", output.getvalue())


if __name__ == "__main__":
    unittest.main()
