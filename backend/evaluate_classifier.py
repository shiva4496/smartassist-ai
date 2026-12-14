import csv
import re
import time
from pathlib import Path

from gemini_intent_classifier import (
    classify_customer_message_gemini,
    IntentClassificationError,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATASET_PATH = (
    PROJECT_ROOT
    / "evaluation"
    / "classification-test-cases.csv"
)

# Keep Gemini requests below the free-tier rate limit.
MIN_REQUEST_INTERVAL_SECONDS = 6.0

_last_request_started_at = None


def wait_for_gemini_request_slot():
    """Maintain at least six seconds between Gemini API requests."""

    global _last_request_started_at

    now = time.monotonic()

    if _last_request_started_at is not None:
        elapsed = now - _last_request_started_at

        remaining = MIN_REQUEST_INTERVAL_SECONDS - elapsed

        if remaining > 0:
            time.sleep(remaining)

    _last_request_started_at = time.monotonic()

REQUIRED_COLUMNS = {
    "case_id",
    "customer_message",
    "expected_intent",
    "expected_matched_channels",
    "expected_needs_clarification",
}


def parse_yes_no(value, case_id):
    """Convert the CSV yes/no value into a Boolean."""

    normalized = value.strip().lower()

    if normalized == "yes":
        return True

    if normalized == "no":
        return False

    raise ValueError(
        f"Invalid clarification expectation in {case_id}."
    )


def load_test_cases(csv_path):
    """Load and validate the classification evaluation dataset."""

    if not csv_path.exists():
        raise FileNotFoundError(
            f"Evaluation dataset not found: {csv_path}"
        )

    with csv_path.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        if not reader.fieldnames:
            raise ValueError("Evaluation CSV has no headers.")

        missing_columns = REQUIRED_COLUMNS - set(reader.fieldnames)

        if missing_columns:
            raise ValueError(
                f"Missing CSV columns: {sorted(missing_columns)}"
            )

        cases = []

        for row in reader:
            case_id = (row.get("case_id") or "").strip()
            customer_message = (
                row.get("customer_message") or ""
            ).strip()
            expected_intent = (
                row.get("expected_intent") or ""
            ).strip()

            if not case_id or not customer_message or not expected_intent:
                raise ValueError(
                    "Every test case needs a case ID, customer message "
                    "and expected intent."
                )

            expected_channels = {
                channel.strip()
                for channel in (
                    row.get("expected_matched_channels") or ""
                ).split("|")
                if channel.strip()
            }

            expected_clarification = parse_yes_no(
                row.get("expected_needs_clarification") or "",
                case_id
            )

            cases.append({
                "case_id": case_id,
                "customer_message": customer_message,
                "expected_intent": expected_intent,
                "expected_channels": expected_channels,
                "expected_clarification": expected_clarification,
            })

    if not cases:
        raise ValueError("Evaluation dataset contains no test cases.")

    return cases

def get_retry_delay_seconds(error_message):
    """Extract retry delay from Gemini API error details."""

    patterns = [
        r"retry in\s+(\d+(?:\.\d+)?)\s*s",
        r"""retryDelay["']?\s*:\s*["'](\d+(?:\.\d+)?)s["']"""
    ]

    for pattern in patterns:
        match = re.search(
            pattern,
            error_message,
            re.IGNORECASE
        )

        if match:
            return float(match.group(1))

    return None

def classify_with_retry(message, max_attempts=2):
    """Retry temporary Gemini 503 and rate-limit 429 failures."""

    for attempt in range(1, max_attempts + 1):
        try:
            wait_for_gemini_request_slot()
            return classify_customer_message_gemini(message)

        except IntentClassificationError as error:
            error_details = str(error)
            error_upper = error_details.upper()

            is_unavailable = (
                "503" in error_upper
                or "UNAVAILABLE" in error_upper
            )

            is_rate_limited = (
                "429" in error_upper
                or "RESOURCE_EXHAUSTED" in error_upper
            )

            if attempt == max_attempts:
                raise

            if is_unavailable:
                delay_seconds = 3 * (2 ** (attempt - 1))

            elif is_rate_limited:
                server_delay = get_retry_delay_seconds(
                    error_details
                )

                if server_delay is None:
                    raise

                delay_seconds = server_delay + 1

            else:
                raise

            print(
                f"Temporary Gemini service issue. "
                f"Retrying in {delay_seconds:.1f} seconds "
                f"(attempt {attempt + 1}/{max_attempts})."
            )

            time.sleep(delay_seconds)


def run_evaluation(csv_path=DATASET_PATH):
    """Run Gemini classification against every labelled test case."""

    cases = load_test_cases(csv_path)

    successful_predictions = 0
    api_errors = 0

    correct_intents = 0
    correct_channels = 0
    correct_clarifications = 0
    exact_matches = 0

    print("=" * 65)
    print("       SMARTASSIST AI - CLASSIFICATION EVALUATION")
    print("=" * 65)

    for case in cases:
        case_id = case["case_id"]

        try:
            prediction = classify_with_retry(
                case["customer_message"]
            )
        except IntentClassificationError as error:
            api_errors += 1

            print(
                f"\n{case_id}: ERROR - "
                f"{type(error).__name__}: {error}"
            )
            continue


        successful_predictions += 1
        intent_correct = (
            prediction["intent"] == case["expected_intent"]
        )

        predicted_channels = set(
            prediction["matched_channels"]
        )

        channels_correct = (
            predicted_channels == case["expected_channels"]
        )

        clarification_correct = (
            prediction["needs_clarification"]
            == case["expected_clarification"]
        )

        correct_intents += int(intent_correct)
        correct_channels += int(channels_correct)
        correct_clarifications += int(clarification_correct)

        exact_match = (
            intent_correct
            and channels_correct
            and clarification_correct
        )

        exact_matches += int(exact_match)

        if exact_match:
            print(f"\n{case_id}: PASS")
        else:
            print(f"\n{case_id}: MISMATCH")

            if not intent_correct:
                print(
                    f"  Intent: expected "
                    f"{case['expected_intent']}, "
                    f"got {prediction['intent']}"
                )

            if not channels_correct:
                print(
                    f"  Channels: expected "
                    f"{sorted(case['expected_channels'])}, "
                    f"got {sorted(predicted_channels)}"
                )

            if not clarification_correct:
                print(
                    f"  Clarification: expected "
                    f"{case['expected_clarification']}, "
                    f"got {prediction['needs_clarification']}"
                )

    def percentage(correct, total):
        if total == 0:
            return 0.0
        return (correct / total) * 100

    print("\n" + "=" * 65)
    print("                 EVALUATION RESULTS")
    print("=" * 65)

    print(f"Total test cases: {len(cases)}")
    print(f"Successful classifications: {successful_predictions}")
    print(f"API/validation errors: {api_errors}")

    print(
        f"\nPrimary intent accuracy: "
        f"{correct_intents}/{successful_predictions} "
        f"({percentage(correct_intents, successful_predictions):.1f}%)"
    )

    print(
        f"Matched-channel accuracy: "
        f"{correct_channels}/{successful_predictions} "
        f"({percentage(correct_channels, successful_predictions):.1f}%)"
    )

    print(
        f"Clarification accuracy: "
        f"{correct_clarifications}/{successful_predictions} "
        f"({percentage(correct_clarifications, successful_predictions):.1f}%)"
    )

    print(
        f"Exact case accuracy: "
        f"{exact_matches}/{successful_predictions} "
        f"({percentage(exact_matches, successful_predictions):.1f}%)"
    )

    print("=" * 65)

    return {
        "total": len(cases),
        "successful": successful_predictions,
        "api_errors": api_errors,
        "intent_accuracy": percentage(
            correct_intents, successful_predictions
        ),
        "channel_accuracy": percentage(
            correct_channels, successful_predictions
        ),
        "clarification_accuracy": percentage(
            correct_clarifications, successful_predictions
        ),
        "exact_accuracy": percentage(
            exact_matches, successful_predictions
        ),
    }


if __name__ == "__main__":
    run_evaluation()