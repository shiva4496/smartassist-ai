import json
import re
from pathlib import Path

from copy import deepcopy

"""
SmartAssist AI - Conversation State Management

Creates and validates the initial state of a customer support conversation.
Conversation state is separate from completed support cases.
"""

from datetime import datetime, timezone
from uuid import uuid4

CONVERSATION_DIR = Path(__file__).resolve().parent / "conversations"

CONVERSATION_ID_PATTERN = re.compile(
    r"^CONV-[A-F0-9]{12}$"
)

VALID_INTENTS = {
    "app_control",
    "cloud_remote_control",
    "alexa_voice_control",
    "google_home_voice_control",
    "pairing_setup",
    "multiple_or_unclear",
}

VALID_CHANNELS = VALID_INTENTS - {"multiple_or_unclear"}

VALID_STATUSES = {
    "active",
    "handed_off",
    "completed",
}

VALID_DIAGNOSTIC_ANSWERS = {
    "affected_devices": {"one", "multiple"},

    "2.4GHz_home_wifi": {"yes", "no", "unknown"},
    "customer_reported_cloud_status": {
        "Connected / Online",
        "Disconnected / Offline (Cloud Unreachable)",
        "Local / LAN Only",
        "Reconnecting / Queued",
        "Unknown / Not visible",
    },

    "in_home_control": {"yes", "no", "unknown"},
    "away_from_home_control": {"yes", "no", "unknown"},
    "cloud_status": {
        "Connected / Online",
        "Disconnected / Offline (Cloud Unreachable)",
        "Local / LAN Only",
        "Reconnecting / Queued",
        "Unknown / Not visible",
    },

    "app_control_works": {"Yes", "No", "Not sure"},
    "account_type": {"registered", "guest", "unknown"},

    "2.4 GHz home Wi-Fi available": {"yes", "no", "unknown"},
    "Home Wi-Fi WPA/WPA2 security": {"yes", "no", "unknown"},
    "ST_Smart hotspot visible": {"yes", "no", "unknown"},
    "Phone connected to ST_Smart": {"yes", "no", "unknown"},
}

SENSITIVE_TERMS = {
    "password",
    "passcode",
    "passphrase",
    "credential",
    "secret",
    "api_key",
    "token",
    "otp",
    "authentication_code",
    "payment_details",
}


class ConversationStateError(Exception):
    """Raised when conversation state is invalid."""


def get_current_timestamp():
    """Return the current UTC timestamp."""

    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def validate_information_keys(keys):
    """Validate a list of required information fields."""

    if not isinstance(keys, list):
        raise ConversationStateError(
            "Information keys must be provided as a list."
        )

    validated = []

    for key in keys:
        if not isinstance(key, str) or not key.strip():
            raise ConversationStateError(
                "Information keys must be non-empty text."
            )

        key = key.strip()

        # Normalize separators and check for sensitive terms
        # anywhere in the field name, including compound names.
        normalized_key = (
            key.lower().replace("-", "_").replace(" ", "_")
        )
        padded_key = f"_{normalized_key}_"

        if any(
            f"_{term}_" in padded_key
            for term in SENSITIVE_TERMS
        ):
            raise ConversationStateError(
                "Sensitive information cannot be requested."
            )

        if key not in validated:
            validated.append(key)

    return validated


def create_conversation(
    intent=None,
    matched_channels=None,
    missing_information=None,
):
    """
    Create a new customer support conversation.

    Raw customer messages and credentials are not stored.
    """

    if intent is not None:
        if not isinstance(intent, str) or intent not in VALID_INTENTS:
            raise ConversationStateError("Invalid conversation intent.")

    if matched_channels is None:
        matched_channels = []

    if not isinstance(matched_channels, list):
        raise ConversationStateError(
            "Matched channels must be provided as a list."
        )

    if any(
        not isinstance(channel, str) or channel not in VALID_CHANNELS
        for channel in matched_channels
    ):
        raise ConversationStateError("Invalid matched channel.")

    if len(matched_channels) != len(set(matched_channels)):
        raise ConversationStateError(
            "Duplicate matched channels are not allowed."
        )

    if intent in VALID_CHANNELS and matched_channels != [intent]:
        raise ConversationStateError(
            "Intent and matched channels must agree."
        )

    if intent == "multiple_or_unclear" and len(matched_channels) == 1:
        raise ConversationStateError(
            "Multiple or unclear intent cannot have one matched channel."
        )

    if missing_information is None:
        missing_information = []

    missing_information = validate_information_keys(
        missing_information
    )

    timestamp = get_current_timestamp()

    conversation = {
        "schema_version": 1,
        "conversation_id": f"CONV-{uuid4().hex[:12].upper()}",
        "created_at_utc": timestamp,
        "updated_at_utc": timestamp,
        "status": "active",
        "intent": intent,
        "matched_channels": matched_channels,
        "known_facts": {},
        "missing_information": missing_information,
        "asked_questions": [],
        "diagnostic_events": [],
        "troubleshooting_actions": [],
        "case_id": None,
        "mandatory_escalation": False,
    }

    return conversation


VALID_ANSWER_SOURCES = {
    "customer",
    "app_screenshot",
    "agent",
    "authorized_integration",
}


def record_answer(
    conversation,
    question_key,
    answer_value,
    answer_source,
    sanitizer,
):
    """
    Store a sanitized customer answer in an active conversation.

    Previous diagnostic events are preserved when an answer changes.
    """

    if not isinstance(conversation, dict):
        raise ConversationStateError(
            "Conversation must be a dictionary."
        )

    if conversation.get("status") != "active":
        raise ConversationStateError(
            "Answers can only be added to active conversations."
        )

    question_key = validate_information_keys([question_key])[0]

    if ( not isinstance(answer_source, str)
        or answer_source not in VALID_ANSWER_SOURCES):
        raise ConversationStateError(
            "Invalid answer source."
        )

    if not callable(sanitizer):
        raise ConversationStateError(
            "A valid answer sanitizer is required."
        )

    if not isinstance(answer_value, (str, int, float, bool)):
        raise ConversationStateError(
            "Answer must be a supported text or scalar value."
        )

    safe_answer = sanitizer(question_key, answer_value)

    if not isinstance(safe_answer, str) or not safe_answer.strip():
        raise ConversationStateError(
            "Sanitized answer cannot be empty."
        )

    if not isinstance(conversation.get("known_facts"), dict):
        raise ConversationStateError(
            "Invalid known-facts structure."
        )

    if not isinstance(conversation.get("missing_information"), list):
        raise ConversationStateError(
            "Invalid missing-information structure."
        )

    if not isinstance(conversation.get("diagnostic_events"), list):
        raise ConversationStateError(
            "Invalid diagnostic-event structure."
        )

    timestamp = get_current_timestamp()

    # Remember the latest answer.
    conversation["known_facts"][question_key] = safe_answer.strip()

    # Remove the question from missing information.
    if question_key in conversation["missing_information"]:
        conversation["missing_information"].remove(question_key)

    # Preserve the answer as a diagnostic event.
    conversation["diagnostic_events"].append({
        "question_key": question_key,
        "answer_value": safe_answer.strip(),
        "answer_source": answer_source,
        "recorded_at_utc": timestamp,
    })

    conversation["updated_at_utc"] = timestamp

    return conversation


def record_question_asked(conversation, question_key):
    """
    Record a question and mark it missing until an answer is received.
    Prevents duplicate question records and missing-information entries.
    """

    if not isinstance(conversation, dict):
        raise ConversationStateError(
            "Conversation must be a dictionary."
        )

    if conversation.get("status") != "active":
        raise ConversationStateError(
            "Questions can only be recorded in active conversations."
        )

    question_key = validate_information_keys([question_key])[0]

    if not isinstance(conversation.get("asked_questions"), list):
        raise ConversationStateError(
            "Invalid asked-questions structure."
        )

    if not isinstance(conversation.get("known_facts"), dict):
        raise ConversationStateError(
            "Invalid known-facts structure."
        )

    if not isinstance(conversation.get("missing_information"), list):
        raise ConversationStateError(
            "Invalid missing-information structure."
        )

    if question_key in conversation["asked_questions"]:
        return False

    conversation["asked_questions"].append(question_key)

    if (
        question_key not in conversation["known_facts"]
        and question_key not in conversation["missing_information"]
    ):
        conversation["missing_information"].append(question_key)

    conversation["updated_at_utc"] = get_current_timestamp()

    return True

def transition_conversation_status(conversation, new_status):
    """
    Safely transition a conversation through its lifecycle.

    Allowed transitions:
    active -> handed_off
    active -> completed
    handed_off -> completed
    """

    if not isinstance(conversation, dict):
        raise ConversationStateError(
            "Conversation must be a dictionary."
        )

    current_status = conversation.get("status")

    if current_status not in VALID_STATUSES:
        raise ConversationStateError(
            "Conversation has an invalid current status."
        )

    if not isinstance(new_status, str) or new_status not in VALID_STATUSES:
        raise ConversationStateError(
            "Invalid target conversation status."
        )

    allowed_transitions = {
        "active": {"handed_off", "completed"},
        "handed_off": {"completed"},
        "completed": set(),
    }

    if new_status not in allowed_transitions[current_status]:
        raise ConversationStateError(
            f"Transition from {current_status} to {new_status} is not allowed."
        )

    conversation["status"] = new_status
    conversation["updated_at_utc"] = get_current_timestamp()

    return conversation

def get_conversation_progress(conversation):
    """
    Determine the next conversation step.

    Returns one of:
    - ready_for_question
    - awaiting_answer
    - ready_for_diagnostic
    """

    if not isinstance(conversation, dict):
        raise ConversationStateError(
            "Conversation must be a dictionary."
        )

    if conversation.get("status") != "active":
        raise ConversationStateError(
            "Conversation is not active."
        )

    known_facts = conversation.get("known_facts")
    missing_information = conversation.get("missing_information")
    asked_questions = conversation.get("asked_questions")

    if not isinstance(known_facts, dict):
        raise ConversationStateError("Invalid known-facts structure.")

    if not isinstance(missing_information, list):
        raise ConversationStateError(
            "Invalid missing-information structure."
        )

    if not isinstance(asked_questions, list):
        raise ConversationStateError(
            "Invalid asked-questions structure."
        )

    # Check whether a previously asked question is still unanswered.
    pending_questions = [
        key for key in asked_questions
        if key not in known_facts
    ]

    if len(pending_questions) > 1:
        raise ConversationStateError(
            "Multiple unanswered questions detected."
        )

    if pending_questions:
        return {
            "state": "awaiting_answer",
            "pending_question": pending_questions[0],
            "next_question": None,
        }

    # Find the next missing question that has not been asked.
    for key in missing_information:

        if key not in known_facts and key not in asked_questions:
            return {
                "state": "ready_for_question",
                "pending_question": None,
                "next_question": key,
            }

    # All required information has been collected.
    if not missing_information:
        return {
            "state": "ready_for_diagnostic",
            "pending_question": None,
            "next_question": None,
        }

    raise ConversationStateError(
        "Conversation has missing information but no available next question."
    )

def validate_conversation_integrity(conversation):
    """
    Validate consistency between saved conversation facts,
    question tracking and diagnostic history.

    Returns True when the conversation is structurally consistent.
    Does not modify the original conversation.
    """

    if not isinstance(conversation, dict):
        raise ConversationStateError(
            "Conversation must be a dictionary."
        )

    known_facts = conversation.get("known_facts")
    missing_information = conversation.get("missing_information")
    asked_questions = conversation.get("asked_questions")
    diagnostic_events = conversation.get("diagnostic_events")

    if not isinstance(known_facts, dict):
        raise ConversationStateError(
            "Invalid known-facts structure."
        )

    # Validate saved facts.
    for question, answer in known_facts.items():

        if not isinstance(question, str) or not question.strip():
            raise ConversationStateError(
                "Invalid known-fact question key."
            )

        if not isinstance(answer, str) or not answer.strip():
            raise ConversationStateError(
                "Known facts cannot contain empty answers."
            )

        allowed_answers = VALID_DIAGNOSTIC_ANSWERS.get(question)

        if (
            allowed_answers is not None
            and answer.strip() not in allowed_answers
        ):
            raise ConversationStateError(
                f"Invalid stored answer for diagnostic question: {question}."
            )

    # Validate question-tracking lists.
    for field_name, values in (
        ("missing_information", missing_information),
        ("asked_questions", asked_questions),
    ):

        if not isinstance(values, list):
            raise ConversationStateError(
                f"Invalid {field_name} structure."
            )

        normalized = []

        for question in values:
            if not isinstance(question, str) or not question.strip():
                raise ConversationStateError(
                    f"Invalid question entry in {field_name}."
                )

            question = question.strip()

            if question in normalized:
                raise ConversationStateError(
                    f"Duplicate question detected in {field_name}."
                )

            normalized.append(question)

    # Reject answered questions that were explicitly tracked
    # but still remain in missing information.
    asked_question_keys = {
        key.strip() for key in asked_questions
    }

    answered_missing = (
        {key.strip() for key in known_facts}
        & {key.strip() for key in missing_information}
        & asked_question_keys
    )

    if answered_missing:
        raise ConversationStateError(
            "Answered questions cannot remain in missing information."
        )

    # Identify the latest recorded answer for each question.
    latest_answers = {}

    for event in diagnostic_events:

        if not isinstance(event, dict):
            raise ConversationStateError(
                "Invalid diagnostic event."
            )

        question = event.get("question_key")
        answer = event.get("answer_value")
        source = event.get("answer_source")

        if not isinstance(question, str) or not question.strip():
            raise ConversationStateError(
                "Invalid diagnostic event question."
            )

        if not isinstance(answer, str) or not answer.strip():
            raise ConversationStateError(
                "Invalid diagnostic event answer."
            )

        if source not in VALID_ANSWER_SOURCES:
            raise ConversationStateError(
                "Invalid diagnostic event answer source."
            )

        latest_answers[question.strip()] = answer.strip()

    # Historical events must agree with the latest saved facts.
    # Facts without historical events remain valid for legacy records.
    for question, answer in latest_answers.items():

        if question not in known_facts:
            raise ConversationStateError(
                "Diagnostic history has no matching known fact."
            )

        if known_facts[question].strip() != answer:
            raise ConversationStateError(
                "Diagnostic history conflicts with the latest known fact."
            )

    return True

def save_conversation(conversation, sanitizer, output_dir=None):
    """
    Save a sanitized conversation as JSON.

    Existing conversation IDs can be updated.
    Temporary files are used to avoid partially written records.
    """

    if not isinstance(conversation, dict):
        raise ConversationStateError(
            "Conversation must be a dictionary."
        )

    if not callable(sanitizer):
        raise ConversationStateError(
            "A valid answer sanitizer is required."
        )

    conversation_id = conversation.get("conversation_id", "")

    if not isinstance(conversation_id, str) or not CONVERSATION_ID_PATTERN.fullmatch(conversation_id):
        raise ConversationStateError(
            "Invalid conversation ID."
        )

    required_fields = {
        "schema_version",
        "conversation_id",
        "created_at_utc",
        "updated_at_utc",
        "status",
        "intent",
        "matched_channels",
        "known_facts",
        "missing_information",
        "asked_questions",
        "diagnostic_events",
        "troubleshooting_actions",
        "case_id",
        "mandatory_escalation",
    }

    if not required_fields.issubset(conversation):
        raise ConversationStateError(
            "Conversation is missing required fields."
        )

    if conversation["status"] not in VALID_STATUSES:
        raise ConversationStateError(
            "Invalid conversation status."
        )

    validate_conversation_integrity(conversation)

    safe_conversation = deepcopy(conversation)

    if not isinstance(safe_conversation["known_facts"], dict):
        raise ConversationStateError(
            "Invalid known-facts structure."
        )


    if not isinstance(safe_conversation["diagnostic_events"], list):
        raise ConversationStateError(
            "Invalid diagnostic-event structure."
        )

    # Sanitize all stored facts before writing them.
    for question, answer in safe_conversation["known_facts"].items():
        safe_answer = sanitizer(question, answer)

        if not isinstance(safe_answer, str) or not safe_answer.strip():
            raise ConversationStateError(
                "Sanitized answer cannot be empty."
            )

        safe_conversation["known_facts"][question] = safe_answer.strip()

    # Sanitize diagnostic history as well.
    for event in safe_conversation["diagnostic_events"]:

        if not isinstance(event, dict):
            raise ConversationStateError(
                "Invalid diagnostic event."
            )

        question = event.get("question_key")
        answer = event.get("answer_value")
        answer_source = event.get("answer_source")

        if (
            not isinstance(question, str)
            or not question.strip()
            or not isinstance(answer, str)
        ):
            raise ConversationStateError(
                "Invalid diagnostic event information."
            )

        if (
            not isinstance(answer_source, str)
            or answer_source not in VALID_ANSWER_SOURCES
        ):
            raise ConversationStateError(
                "Invalid diagnostic answer source."
            )

        safe_answer = sanitizer(question, answer)

        if not isinstance(safe_answer, str) or not safe_answer.strip():
            raise ConversationStateError(
                "Sanitized diagnostic answer cannot be empty."
            )

        event["answer_value"] = safe_answer.strip()

    directory = (
        Path(output_dir)
        if output_dir is not None
        else CONVERSATION_DIR
    )

    if not directory.is_dir():
        raise FileNotFoundError(
            f"Conversation directory does not exist: {directory}"
        )

    file_path = directory / f"{conversation_id}.json"
    temporary_path = directory / f"{conversation_id}.json.tmp"

    try:
        with temporary_path.open("w", encoding="utf-8") as file:
            json.dump(
                safe_conversation,
                file,
                indent=4,
                ensure_ascii=False
            )
            file.write("\n")

        temporary_path.replace(file_path)

    finally:
        if temporary_path.exists():
            temporary_path.unlink()

    return file_path


def load_conversation(conversation_id, input_dir=None):
    """
    Load an existing conversation using its conversation ID.
    """

    if not isinstance(conversation_id, str) or not CONVERSATION_ID_PATTERN.fullmatch(conversation_id):
        raise ConversationStateError(
            "Invalid conversation ID."
        )

    directory = (
        Path(input_dir)
        if input_dir is not None
        else CONVERSATION_DIR
    )

    file_path = directory / f"{conversation_id}.json"

    if not file_path.is_file():
        raise FileNotFoundError(
            f"Conversation not found: {conversation_id}"
        )

    try:
        with file_path.open("r", encoding="utf-8") as file:
            conversation = json.load(file)

    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise ConversationStateError(
            "Stored conversation contains invalid or corrupted JSON."
        ) from error

    if not isinstance(conversation, dict):
        raise ConversationStateError(
            "Stored conversation has an invalid structure."
        )

    if conversation.get("conversation_id") != conversation_id:
        raise ConversationStateError(
            "Stored conversation ID does not match the requested ID."
        )

    required_fields = {
        "schema_version",
        "conversation_id",
        "created_at_utc",
        "updated_at_utc",
        "status",
        "intent",
        "matched_channels",
        "known_facts",
        "missing_information",
        "asked_questions",
        "diagnostic_events",
        "troubleshooting_actions",
        "case_id",
        "mandatory_escalation",
    }

    if not required_fields.issubset(conversation):
        raise ConversationStateError(
            "Stored conversation is missing required fields."
        )

    if conversation["status"] not in VALID_STATUSES:
        raise ConversationStateError(
            "Stored conversation has an invalid status."
        )
    validate_conversation_integrity(conversation)
    return conversation
