import csv
import json

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]

REPORT_DIR = PROJECT_ROOT / "evaluation" / "reports"

HISTORY_PATH = REPORT_DIR / "classification-history.csv"


def load_historical_reports(report_dir=REPORT_DIR):
    """Load and validate historical classification reports."""

    if not report_dir.exists():
        raise FileNotFoundError(
            f"Report directory not found: {report_dir}"
        )

    report_files = sorted(
        report_dir.glob("classification-evaluation-*.json")
    )

    if not report_files:
        raise ValueError(
            "No classification evaluation reports found."
        )

    reports = []

    for path in report_files:

        with path.open(
            "r",
            encoding="utf-8"
        ) as file:
            report = json.load(file)

        required_fields = {
            "generated_at_utc",
            "total_cases",
            "successful_predictions",
            "api_errors",
            "execution_coverage_pct",
            "exact_accuracy_pct",
            "intent_analytics",
        }

        if not required_fields.issubset(report):
            raise ValueError(
                f"Invalid evaluation report: {path.name}"
            )

        reports.append({
            "report_file": path.name,
            "report": report,
        })

    reports.sort(
        key=lambda item: item["report"]["generated_at_utc"]
    )

    return reports


def build_history_records(reports):
    """Convert historical reports into flat CSV records."""

    records = []

    for item in reports:

        report = item["report"]

        analytics = report["intent_analytics"]

        record = {
            "generated_at_utc": report["generated_at_utc"],
            "report_file": item["report_file"],
            "total_cases": report["total_cases"],
            "successful_predictions": report[
                "successful_predictions"
            ],
            "api_errors": report["api_errors"],
            "execution_coverage_pct": report[
                "execution_coverage_pct"
            ],
            "exact_accuracy_pct": report["exact_accuracy_pct"],
        }

        for intent, metrics in sorted(
            analytics["per_intent"].items()
        ):

            record[f"{intent}_support"] = metrics["support"]

            record[f"{intent}_correct"] = metrics["correct"]

            record[f"{intent}_recall_pct"] = metrics["recall_pct"]

        records.append(record)

    return records


def save_history_csv(records, output_path=HISTORY_PATH):
    """Save consolidated evaluation history to CSV."""

    if not records:
        raise ValueError("No historical records to save.")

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
    """Display historical accuracy and reliability."""

    print("=" * 70)
    print("          SMARTASSIST AI - HISTORICAL PERFORMANCE")
    print("=" * 70)

    for index, record in enumerate(records):

        print(f"\nEvaluation {index + 1}")

        print("Date:", record["generated_at_utc"])
        print("Dataset size:", record["total_cases"])

        print(
            "Exact accuracy:",
            record["exact_accuracy_pct"],
            "%"
        )

        print(
            "Execution coverage:",
            record["execution_coverage_pct"],
            "%"
        )

        print("API errors:", record["api_errors"])

    print("\n" + "=" * 70)

    if len(records) >= 2:

        previous = records[-2]["exact_accuracy_pct"]
        latest = records[-1]["exact_accuracy_pct"]

        change = round(latest - previous, 2)

        print("Accuracy change:", change, "percentage points")

        if change > 0:
            print("Trend: Improving")
        elif change < 0:
            print("Trend: Declining")
        else:
            print("Trend: Unchanged")

    else:
        print("Trend: Baseline established.")
        print("A second evaluation is required for comparison.")

    print("=" * 70)


def run_history():
    """Generate and display the historical performance report."""

    reports = load_historical_reports()

    records = build_history_records(reports)

    print_history(records)

    history_path = save_history_csv(records)

    print("\nHistorical CSV saved:", history_path)

    return records


if __name__ == "__main__":
    run_history()