import csv
import json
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
    """Run the diagnostic and safety evaluation dataset."""

    cases = load_test_cases(csv_path)

    action_total = 0
    action_passed = 0

    safety_total = 0
    safety_passed = 0

    critical_total = 0
    critical_failures = 0

    errors = 0
    overall_passed = 0

    print("=" * 65)
    print("       SMARTASSIST AI - DIAGNOSTIC QUALITY EVALUATION")
    print("=" * 65)

    for case in cases:

        case_id = case["case_id"]
        is_safety = (
            case["function_name"]
            == "detect_critical_safety_issue"
        )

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

            if case["critical_safety_flag"]:
                critical_failures += 1

            print(
                f"\n{case_id}: ERROR - "
                f"{type(error).__name__}: {error}"
            )
            continue

        if passed:
            overall_passed += 1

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

    def percentage(correct, total):
        if total == 0:
            return 0.0

        return correct / total * 100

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

    return {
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
    }


if __name__ == "__main__":
    run_evaluation()