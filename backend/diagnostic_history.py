
import csv
import json

from datetime import datetime
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]

REPORT_DIR = PROJECT_ROOT / "evaluation" / "reports"

HISTORY_PATH = REPORT_DIR / "diagnostic-history.csv"


REQUIRED_FIELDS = {
    "generated_at_utc",
    "total_cases",
    "action_accuracy_pct",
    "safety_accuracy_pct",
    "overall_accuracy_pct",
    "critical_safety_failures",
    "execution_errors",
    "function_metrics",
    "safety_confusion_matrix",
}


def load_historical_reports(report_dir=REPORT_DIR):
    """Load and validate historical diagnostic reports."""

    if not report_dir.exists():
        raise FileNotFoundError(
            f"Report directory not found: {report_dir}"
        )

    report_files = sorted(
        report_dir.glob("diagnostic-evaluation-*.json")
    )

    if not report_files:
        raise ValueError(
            "No diagnostic evaluation reports found."
        )

    reports = []

    for path in report_files:

        with path.open("r", encoding="utf-8") as file:
            report = json.load(file)

        if not isinstance(report, dict):
            raise ValueError(
                f"Invalid report structure: {path.name}"
            )

        missing = REQUIRED_FIELDS - set(report)

        if missing:
            raise ValueError(
                f"Missing fields in {path.name}: {sorted(missing)}"
            )

        if not isinstance(report["function_metrics"], dict):
            raise ValueError(
                f"Invalid function metrics in {path.name}"
            )

        if not isinstance(report["safety_confusion_matrix"], dict):
            raise ValueError(
                f"Invalid safety metrics in {path.name}"
            )

        reports.append({
            "report_file": path.name,
            "report": report,
        })

    reports.sort(
        key=lambda item: datetime.fromisoformat(
            item["report"]["generated_at_utc"].replace("Z", "+00:00")
        )
    )

    return reports


def build_history_records(reports):
    """Convert diagnostic reports into flat historical records."""

    records = []

    for item in reports:

        report = item["report"]

        record = {
            "generated_at_utc": report["generated_at_utc"],
            "report_file": item["report_file"],
            "total_cases": report["total_cases"],
            "action_accuracy_pct": report["action_accuracy_pct"],
            "safety_accuracy_pct": report["safety_accuracy_pct"],
            "overall_accuracy_pct": report["overall_accuracy_pct"],
            "critical_safety_failures": report[
                "critical_safety_failures"
            ],
            "execution_errors": report["execution_errors"],
        }

        for function_name, metrics in sorted(
            report["function_metrics"].items()
        ):

            total = metrics["total"]
            passed = metrics["passed"]

            accuracy = (
                round(passed / total * 100, 2)
                if total else 0.0
            )

            record[f"{function_name}_total"] = total
            record[f"{function_name}_passed"] = passed
            record[f"{function_name}_accuracy_pct"] = accuracy

        safety = report["safety_confusion_matrix"]

        for metric in (
            "true_positives",
            "true_negatives",
            "false_positives",
            "false_negatives",
            "sensitivity_pct",
            "specificity_pct",
        ):
            if metric not in safety:
                raise ValueError(
                    f"Missing safety metric: {metric}"
                )

            record[metric] = safety[metric]

        records.append(record)

    return records


def save_history_csv(records, output_path=HISTORY_PATH):
    """Save consolidated diagnostic history as CSV."""

    if not records:
        raise ValueError("No diagnostic history records to save.")

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    fieldnames = list(records[0].keys())

    with output_path.open(
        "w",
        encoding="utf-8",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(records)

    return output_path


def print_history(records):
    """Display diagnostic accuracy trends."""

    print("=" * 70)
    print("       SMARTASSIST AI - DIAGNOSTIC HISTORY")
    print("=" * 70)

    for index, record in enumerate(records, start=1):

        print(f"\nEvaluation {index}")

        print("Date:", record["generated_at_utc"])
        print("Total cases:", record["total_cases"])

        print(
            "Overall accuracy:",
            record["overall_accuracy_pct"],
            "%"
        )

        print(
            "Safety sensitivity:",
            record["sensitivity_pct"],
            "%"
        )

        print(
            "Safety specificity:",
            record["specificity_pct"],
            "%"
        )

        print(
            "Critical safety failures:",
            record["critical_safety_failures"]
        )

        print(
            "Execution errors:",
            record["execution_errors"]
        )

    print("\n" + "=" * 70)

    if len(records) >= 2:

        previous = records[-2]["overall_accuracy_pct"]
        latest = records[-1]["overall_accuracy_pct"]

        change = round(latest - previous, 2)

        print("Overall accuracy change:", change, "percentage points")

        if change > 0:
            print("Trend: Improving")
        elif change < 0:
            print("Trend: Declining")
        else:
            print("Trend: Unchanged")

    else:
        print("Trend: Diagnostic baseline established.")
        print("A second evaluation is required for comparison.")

    print("=" * 70)


def run_history():
    """Generate and display historical diagnostic performance."""

    reports = load_historical_reports()

    records = build_history_records(reports)

    print_history(records)

    history_path = save_history_csv(records)

    print("\nDiagnostic history CSV saved:", history_path)

    return records


if __name__ == "__main__":
    run_history()
