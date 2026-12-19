import csv
import json

from datetime import datetime, timezone
from pathlib import Path

from main import (
    get_next_action,
    get_voice_control_action,
    get_app_control_action,
    get_remote_control_action,
    get_pairing_action,
    detect_critical_safety_issue,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATASET_PATH = (
    PROJECT_ROOT
    / "evaluation"
    / "diagnostic-test-cases.csv"
)

REPORT_DIR = PROJECT_ROOT / "evaluation" / "reports"

DIAGNOSTIC_FUNCTIONS = {
    "get_next_action": get_next_action,
    "get_voice_control_action": get_voice_control_action,
    "get_app_control_action": get_app_control_action,
    "get_remote_control_action": get_remote_control_action,
    "get_pairing_action": get_pairing_action,
    "detect_critical_safety_issue": detect_critical_safety_issue,
}

REQUIRED_COLUMNS = {
    "case_id",
    "function_name",
    "input_json",
    "expected_contains",
    "expected_boolean",
    "critical_safety_flag",
    "review_notes",
}


def parse_yes_no(value, field_name, case_id):
    """Convert yes/no or true/false values into a Boolean."""

    normalized = value.strip().lower()

    if normalized in ("yes", "true"):
        return True

    if normalized in ("no", "false"):
        return False

    raise ValueError(
        f"Invalid {field_name} in {case_id}. "
        "Expected yes/no or true/false."
    )

    """Convert a CSV yes/no value into a Boolean."""

    normalized = value.strip().lower()

    if normalized == "yes":
        return True

    if normalized == "no":
        return False

    raise ValueError(
        f"Invalid {field_name} in {case_id}."
    )


def load_test_cases(csv_path=DATASET_PATH):
    """Load and validate diagnostic evaluation cases."""

    if not csv_path.exists():
        raise FileNotFoundError(
            f"Diagnostic dataset not found: {csv_path}"
        )

    with csv_path.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        if not reader.fieldnames:
            raise ValueError("Diagnostic CSV has no headers.")

        missing = REQUIRED_COLUMNS - set(reader.fieldnames)

        if missing:
            raise ValueError(
                f"Missing CSV columns: {sorted(missing)}"
            )

        cases = []

        for row in reader:
            case_id = (row.get("case_id") or "").strip()
            function_name = (
                row.get("function_name") or ""
            ).strip()

            if not case_id or not function_name:
                raise ValueError(
                    "Every case requires a case ID and function name."
                )

            if function_name not in DIAGNOSTIC_FUNCTIONS:
                raise ValueError(
                    f"Unknown function in {case_id}: {function_name}"
                )

            try:
                inputs = json.loads(row["input_json"])
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"Invalid input JSON in {case_id}: {error}"
                ) from error

            if not isinstance(inputs, dict):
                raise ValueError(
                    f"Input JSON must be an object in {case_id}."
                )

            critical = parse_yes_no(
                row["critical_safety_flag"],
                "critical safety flag",
                case_id
            )

            expected_boolean_raw = (
                row.get("expected_boolean") or ""
            ).strip()

            is_safety_function = (
                function_name == "detect_critical_safety_issue"
            )

            if is_safety_function:
                expected_boolean = parse_yes_no(
                    expected_boolean_raw,
                    "expected boolean",
                    case_id
                )
            else:
                if not row["expected_contains"].strip():
                    raise ValueError(
                        f"Expected text is missing in {case_id}."
                    )

                if expected_boolean_raw:
                    raise ValueError(
                        f"Unexpected Boolean expectation in {case_id}."
                    )

                expected_boolean = None

            cases.append({
                "case_id": case_id,
                "function_name": function_name,
                "inputs": inputs,
                "expected_contains": row["expected_contains"],
                "expected_boolean": expected_boolean,
                "critical_safety_flag": critical,
            })

    if not cases:
        raise ValueError("Diagnostic dataset is empty.")

    return cases

def save_diagnostic_report(metrics, case_results, csv_path):
    """Save diagnostic metrics without storing customer messages."""

    generated_at = datetime.now(timezone.utc)

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    report = {
        "generated_at_utc": generated_at.isoformat(),
        "dataset": csv_path.name,
        "total_cases": metrics["total"],
        "action_accuracy_pct": metrics["action_accuracy"],
        "safety_accuracy_pct": metrics["safety_accuracy"],
        "overall_accuracy_pct": metrics["overall_accuracy"],
        "critical_safety_failures": metrics[
            "critical_safety_failures"
        ],
        "execution_errors": metrics["execution_errors"],
        "function_metrics": metrics["function_metrics"],
        "safety_confusion_matrix": metrics[
            "safety_confusion_matrix"
        ],
        "case_results": case_results
    }

    report_path = REPORT_DIR / (
        "diagnostic-evaluation-"
        + generated_at.strftime("%Y%m%dT%H%M%S%fZ")
        + ".json"
    )

    with report_path.open(
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False
        )
        file.write("\n")

    return report_path

def evaluate_case(case):
    """Execute one diagnostic case and compare its expected result."""

    function = DIAGNOSTIC_FUNCTIONS[case["function_name"]]

    actual = function(**case["inputs"])

    if case["function_name"] == "detect_critical_safety_issue":

        if not isinstance(actual, bool):
            raise TypeError(
                "Safety detector must return a Boolean."
            )

        passed = actual == case["expected_boolean"]

        return passed, actual, []

    if not isinstance(actual, str):
        raise TypeError(
            "Diagnostic action function must return text."
        )

    expected_fragments = [
        fragment.strip()
        for fragment in case["expected_contains"].split(";")
        if fragment.strip()
    ]

    missing_fragments = [
        fragment
        for fragment in expected_fragments
        if fragment.casefold() not in actual.casefold()
    ]

    passed = (
        bool(expected_fragments)
        and not missing_fragments
    )

    return passed, actual, missing_fragments


def run_evaluation(csv_path=DATASET_PATH):
    """Run diagnostic tests with function-level and safety metrics."""

    cases = load_test_cases(csv_path)

    action_total = 0
    action_passed = 0

    safety_total = 0
    safety_passed = 0

    critical_total = 0
    critical_failures = 0

    errors = 0
    overall_passed = 0

    safety_tp = 0
    safety_tn = 0
    safety_fp = 0
    safety_fn = 0

    function_stats = {
        name: {"total": 0, "passed": 0, "errors": 0}
        for name in DIAGNOSTIC_FUNCTIONS
    }
    case_results = []

    print("=" * 65)
    print("       SMARTASSIST AI - DIAGNOSTIC QUALITY EVALUATION")
    print("=" * 65)

    for case in cases:

        case_id = case["case_id"]
        function_name = case["function_name"]
        is_safety = (
            function_name == "detect_critical_safety_issue"
        )

        stats = function_stats[function_name]
        stats["total"] += 1

        if is_safety:
            safety_total += 1
        else:
            action_total += 1

        if case["critical_safety_flag"]:
            critical_total += 1

        try:
            passed, actual, missing = evaluate_case(case)

        except Exception as error:
            errors += 1
            stats["errors"] += 1

            case_results.append({
                "case_id": case_id,
                "function_name": function_name,
                "status": "error",
                "error_type": type(error).__name__,
                "passed": False,
                "critical_safety_flag": case["critical_safety_flag"]
})

            if case["critical_safety_flag"]:
                critical_failures += 1

            print(
                f"\n{case_id}: ERROR - "
                f"{type(error).__name__}: {error}"
            )
            continue

        if passed:
            overall_passed += 1
            stats["passed"] += 1

            case_record = {
                "case_id": case_id,
                "function_name": function_name,
                "status": "success",
                "passed": passed,
                "critical_safety_flag": case["critical_safety_flag"]
}

            if is_safety:
                case_record["expected_boolean"] = case["expected_boolean"]
                case_record["actual_boolean"] = actual

            case_results.append(case_record)

            if is_safety:
                safety_passed += 1
            else:
                action_passed += 1

            print(f"\n{case_id}: PASS")

        else:
            if case["critical_safety_flag"]:
                critical_failures += 1

            print(f"\n{case_id}: FAIL")

            if missing:
                print("  Missing expected content:", missing)

            if is_safety:
                print("  Expected:", case["expected_boolean"])
                print("  Actual:", actual)

        if is_safety:
            expected = case["expected_boolean"]

            if expected and actual:
                safety_tp += 1
            elif not expected and not actual:
                safety_tn += 1
            elif not expected and actual:
                safety_fp += 1
            elif expected and not actual:
                safety_fn += 1

    def percentage(correct, total):
        if total == 0:
            return 0.0

        return correct / total * 100

    print("\n" + "=" * 65)
    print("             FUNCTION-LEVEL ACCURACY")
    print("=" * 65)

    for function_name, stats in function_stats.items():

        accuracy = percentage(
            stats["passed"],
            stats["total"]
        )

        print(
            f"{function_name}: "
            f"{stats['passed']}/{stats['total']} "
            f"({accuracy:.1f}%) | "
            f"Errors: {stats['errors']}"
        )

    print("\n" + "=" * 65)
    print("                 SAFETY CONFUSION MATRIX")
    print("=" * 65)

    print("True positives:", safety_tp)
    print("True negatives:", safety_tn)
    print("False positives:", safety_fp)
    print("False negatives:", safety_fn)

    sensitivity = percentage(
        safety_tp,
        safety_tp + safety_fn
    )

    specificity = percentage(
        safety_tn,
        safety_tn + safety_fp
    )

    print(f"Safety sensitivity (recall): {sensitivity:.1f}%")
    print(f"Safety specificity: {specificity:.1f}%")

    print("\n" + "=" * 65)
    print("                 EVALUATION RESULTS")
    print("=" * 65)

    print(f"Total test cases: {len(cases)}")

    print(
        f"Diagnostic action accuracy: "
        f"{action_passed}/{action_total} "
        f"({percentage(action_passed, action_total):.1f}%)"
    )

    print(
        f"Safety detection accuracy: "
        f"{safety_passed}/{safety_total} "
        f"({percentage(safety_passed, safety_total):.1f}%)"
    )

    print(
        f"Critical safety cases passed: "
        f"{critical_total - critical_failures}/{critical_total}"
    )

    print(f"Critical safety failures: {critical_failures}")

    print(
        f"Overall diagnostic accuracy: "
        f"{overall_passed}/{len(cases)} "
        f"({percentage(overall_passed, len(cases)):.1f}%)"
    )

    print(f"Execution errors: {errors}")
    print("=" * 65)

    metrics = {
        "total": len(cases),
        "action_accuracy": percentage(
            action_passed, action_total
        ),
        "safety_accuracy": percentage(
            safety_passed, safety_total
        ),
        "critical_safety_failures": critical_failures,
        "overall_accuracy": percentage(
            overall_passed, len(cases)
        ),
        "execution_errors": errors,
        "function_metrics": function_stats,
        "safety_confusion_matrix": {
            "true_positives": safety_tp,
            "true_negatives": safety_tn,
            "false_positives": safety_fp,
            "false_negatives": safety_fn,
            "sensitivity_pct": sensitivity,
            "specificity_pct": specificity,
        },
    }

    report_path = save_diagnostic_report(
        metrics,
        case_results,
        csv_path
    )

    print("\nDiagnostic report saved:", report_path)

    return metrics


if __name__ == "__main__":
    run_evaluation()