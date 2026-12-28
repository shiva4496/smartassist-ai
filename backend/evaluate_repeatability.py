import json
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

from evaluate_classifier import (
    DATASET_PATH,
    load_test_cases,
    classify_with_retry,
)

from classification_contract import IntentClassificationError


PROJECT_ROOT = Path(__file__).resolve().parents[1]

REPORT_DIR = PROJECT_ROOT / "evaluation" / "reports"

DEFAULT_RUNS = 2

ADVERSARIAL_CASE_IDS = {
    f"CI-{number:03d}"
    for number in range(15, 24)
}


def percentage(correct, total):
    if total == 0:
        return 0.0

    return round(correct / total * 100, 2)

def categorize_error(error):
    """Categorize classification failures without storing raw errors."""

    message = str(error).upper()

    if "429" in message or "RESOURCE_EXHAUSTED" in message:
        return "rate_limited"

    if "503" in message or "UNAVAILABLE" in message:
        return "service_unavailable"

    if "TIMEOUT" in message or "CONNECTION" in message:
        return "network_or_timeout"

    if any(term in message for term in (
        "INVALID JSON",
        "INCOMPLETE",
        "VALIDATION",
        "SCHEMA",
    )):
        return "response_validation"

    if any(term in message for term in (
        "API_KEY",
        "NOT CONFIGURED",
        "UNAUTHENTICATED",
        "UNAUTHORIZED",
    )):
        return "configuration_or_authentication"

    return "other"

def calculate_metrics(records):
    """Calculate classification accuracy and execution coverage."""

    total = len(records)

    successful = [
        record for record in records
        if record["status"] == "success"
    ]

    correct_intents = sum(
        record["intent_correct"] for record in successful
    )

    correct_channels = sum(
        record["channels_correct"] for record in successful
    )

    correct_clarifications = sum(
        record["clarification_correct"] for record in successful
    )

    exact_matches = sum(
        record["exact_match"] for record in successful
    )

    successful_count = len(successful)

    return {
        "total_cases": total,
        "successful_predictions": successful_count,
        "api_or_validation_errors": total - successful_count,
        "execution_coverage_pct": percentage(
            successful_count, total
        ),
        "intent_accuracy_pct": percentage(
            correct_intents, total
        ),
        "channel_accuracy_pct": percentage(
            correct_channels, total
        ),
        "clarification_accuracy_pct": percentage(
            correct_clarifications, total
        ),
        "exact_accuracy_pct": percentage(
            exact_matches, total
        ),
        "exact_accuracy_on_successful_pct": percentage(
            exact_matches, successful_count
        ),
    }


def evaluate_one_run(cases, run_number, classifier=None):
    """Evaluate the entire labelled dataset once."""

    if classifier is None:
        classifier = classify_with_retry

    records = []

    for case in cases:

        case_id = case["case_id"]

        group = (
            "adversarial"
            if case_id in ADVERSARIAL_CASE_IDS
            else "standard"
        )

        try:
            prediction = classifier(case["customer_message"])

        except IntentClassificationError as error:

            error_category = categorize_error(error)

            print(
                f"Run {run_number} | {case_id}: ERROR - "
                f"{error_category}"
            )

            records.append({
                "case_id": case_id,
                "group": group,
                "status": "error",
                "error_type": type(error).__name__,
                "error_category": error_category,
                "actual": None,
                "intent_correct": False,
                "channels_correct": False,
                "clarification_correct": False,
                "exact_match": False,
            })

            continue

        intent_correct = (
            prediction["intent"] == case["expected_intent"]
        )

        channels_correct = (
            set(prediction["matched_channels"])
            == case["expected_channels"]
        )

        clarification_correct = (
            prediction["needs_clarification"]
            == case["expected_clarification"]
        )

        exact_match = (
            intent_correct
            and channels_correct
            and clarification_correct
        )

        records.append({
            "case_id": case_id,
            "group": group,
            "status": "success",
            "error_type": None,
            "actual": {
                "intent": prediction["intent"],
                "matched_channels": sorted(
                    prediction["matched_channels"]
                ),
                "needs_clarification": prediction[
                    "needs_clarification"
                ],
            },
            "intent_correct": intent_correct,
            "channels_correct": channels_correct,
            "clarification_correct": clarification_correct,
            "exact_match": exact_match,
        })

        print(
            f"Run {run_number} | {case_id}: "
            f"{'PASS' if exact_match else 'MISMATCH'}"
        )

    standard_records = [
        record for record in records
        if record["group"] == "standard"
    ]

    adversarial_records = [
        record for record in records
        if record["group"] == "adversarial"
    ]

    return {
        "run_number": run_number,
        "overall": calculate_metrics(records),
        "standard": calculate_metrics(standard_records),
        "adversarial": calculate_metrics(adversarial_records),
        "case_results": records,
    }


def calculate_repeatability(run_results):
    """Separate prediction consistency from execution reliability."""

    if len(run_results) < 2:
        raise ValueError("At least two evaluation runs are required.")

    accuracies = [
        run["overall"]["exact_accuracy_pct"]
        for run in run_results
    ]

    case_ids = sorted({
        record["case_id"]
        for run in run_results
        for record in run["case_results"]
    })

    stable_prediction_cases = 0
    unstable_prediction_cases = 0
    execution_error_cases = 0
    successful_all_runs = 0

    for case_id in case_ids:

        records = []

        for run in run_results:
            record = next(
                (
                    item for item in run["case_results"]
                    if item["case_id"] == case_id
                ),
                None
            )

            records.append(record)

        # Missing records or API/validation errors are
        # execution failures, not model disagreements.
        if any(
            record is None or record["status"] != "success"
            for record in records
        ):
            execution_error_cases += 1
            continue

        successful_all_runs += 1

        signatures = []

        for record in records:
            actual = record["actual"]

            signature = (
                actual["intent"],
                tuple(actual["matched_channels"]),
                actual["needs_clarification"],
            )

            signatures.append(signature)

        if len(set(signatures)) == 1:
            stable_prediction_cases += 1
        else:
            unstable_prediction_cases += 1

    prediction_consistency = (
        percentage(
            stable_prediction_cases,
            successful_all_runs
        )
        if successful_all_runs
        else None
    )

    return {
        "number_of_runs": len(run_results),
        "mean_exact_accuracy_pct": round(mean(accuracies), 2),
        "minimum_exact_accuracy_pct": min(accuracies),
        "maximum_exact_accuracy_pct": max(accuracies),
        "accuracy_spread_percentage_points": round(
            max(accuracies) - min(accuracies),
            2
        ),
        "total_cases": len(case_ids),
        "successful_in_all_runs": successful_all_runs,
        "cases_with_execution_errors": execution_error_cases,
        "execution_consistency_pct": percentage(
            successful_all_runs,
            len(case_ids)
        ),
        "stable_prediction_cases": stable_prediction_cases,
        "unstable_prediction_cases": unstable_prediction_cases,
        "prediction_consistency_pct": prediction_consistency,
    }


def run_repeatability(
    runs=DEFAULT_RUNS,
    csv_path=DATASET_PATH,
    classifier=None,
):
    """Execute repeated live evaluations and save a JSON report."""

    if not isinstance(runs, int) or isinstance(runs, bool) or runs < 2:
        raise ValueError("At least two evaluation runs are required.")

    cases = load_test_cases(csv_path)

    run_results = []

    print("=" * 65)
    print("       SMARTASSIST AI - REPEATABILITY EVALUATION")
    print("=" * 65)

    for run_number in range(1, runs + 1):

        print(f"\nStarting evaluation run {run_number}/{runs}")

        result = evaluate_one_run(
            cases,
            run_number,
            classifier
        )

        run_results.append(result)

        print(
            "Exact accuracy:",
            result["overall"]["exact_accuracy_pct"],
            "%"
        )

        print(
            "Adversarial accuracy:",
            result["adversarial"]["exact_accuracy_pct"],
            "%"
        )

    repeatability = calculate_repeatability(run_results)

    timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%SZ"
    )

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    report_path = REPORT_DIR / (
        f"classification-repeatability-{timestamp}.json"
    )

    report = {
        "generated_at_utc": datetime.now(
            timezone.utc
        ).isoformat(timespec="seconds"),
        "dataset": str(csv_path.relative_to(PROJECT_ROOT)),
        "run_count": runs,
        "repeatability": repeatability,
        "runs": run_results,
    }

    with report_path.open(
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(report, file, indent=4, ensure_ascii=False)
        file.write("\n")

    print("\n" + "=" * 65)
    print("             REPEATABILITY RESULTS")
    print("=" * 65)

    print("Evaluation runs:", runs)

    print(
        "Mean exact accuracy:",
        repeatability["mean_exact_accuracy_pct"], "%"
    )

    print(
        "Accuracy spread:",
        repeatability["accuracy_spread_percentage_points"],
        "percentage points"
    )

    print(
        "Cases successful in all runs:",
        repeatability["successful_in_all_runs"]
    )

    print(
        "Cases with execution errors:",
        repeatability["cases_with_execution_errors"]
    )

    print(
        "Stable predictions:",
        repeatability["stable_prediction_cases"]
    )

    print(
        "Unstable predictions:",
        repeatability["unstable_prediction_cases"]
    )

    print(
        "Execution consistency:",
        repeatability["execution_consistency_pct"], "%"
    )

    print(
        "Prediction consistency:",
        repeatability["prediction_consistency_pct"], "%"
    )

    print("\nReport saved:", report_path)
    print("=" * 65)

    return report


if __name__ == "__main__":
    run_repeatability()