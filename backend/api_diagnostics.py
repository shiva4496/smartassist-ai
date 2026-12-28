from main import (
    CLOUD_STATUS_OPTIONS,
    get_voice_control_action,
    get_app_control_action,
    get_remote_control_action,
    get_pairing_action,
)

YES_NO_UNKNOWN = [
    {"label": "Yes", "value": "yes"},
    {"label": "No", "value": "no"},
    {"label": "Not sure", "value": "unknown"},
]

CLOUD_STATUS_CHOICES = [
    {"label": value, "value": value}
    for value in CLOUD_STATUS_OPTIONS.values()
]


QUESTION_DEFINITIONS = {
    "affected_devices": {
        "question": "How many devices are affected?",
        "options": [
            {"label": "Only one device", "value": "one"},
            {"label": "Multiple devices", "value": "multiple"},
        ],
    },
    "2.4GHz_home_wifi": {
        "question": "Is your device connected to the 2.4 GHz home Wi-Fi?",
        "options": YES_NO_UNKNOWN,
    },
    "customer_reported_cloud_status": {
        "question": "What cloud status does the Sternet Smart app show?",
        "options": CLOUD_STATUS_CHOICES,
    },
    "app_control_works": {
        "question": "Does the device work in the Sternet Smart app?",
        "options": [
            {"label": "Yes", "value": "Yes"},
            {"label": "No", "value": "No"},
            {"label": "Not sure", "value": "Not sure"},
        ],
    },
    "account_type": {
        "question": "What type of Sternet Smart account do you use?",
        "options": [
            {"label": "Registered account", "value": "registered"},
            {"label": "Guest login", "value": "guest"},
            {"label": "Not sure", "value": "unknown"},
        ],
    },
    "cloud_status": {
        "question": "What cloud status does the Sternet Smart app show?",
        "options": CLOUD_STATUS_CHOICES,
    },
    "in_home_control": {
        "question": "Can you control the light while connected to home Wi-Fi?",
        "options": YES_NO_UNKNOWN,
    },
    "away_from_home_control": {
        "question": "Can you control the light when away from home?",
        "options": YES_NO_UNKNOWN,
    },
    "2.4 GHz home Wi-Fi available": {
        "question": "Is a 2.4 GHz home Wi-Fi network available?",
        "options": YES_NO_UNKNOWN,
    },
    "Home Wi-Fi WPA/WPA2 security": {
        "question": "Does your home Wi-Fi use WPA/WPA2 security?",
        "options": YES_NO_UNKNOWN,
    },
    "ST_Smart hotspot visible": {
        "question": "Can you see the temporary ST_Smart Wi-Fi hotspot?",
        "options": YES_NO_UNKNOWN,
    },
    "Phone connected to ST_Smart": {
        "question": "Has your phone connected to ST_Smart when prompted?",
        "options": YES_NO_UNKNOWN,
    },
}


def get_next_question_key(intent, known_facts):
    """Return the next diagnostic question using existing CLI branches."""

    if not isinstance(known_facts, dict):
        raise ValueError("Known facts must be a dictionary.")

    def check_question(key):
        if key not in QUESTION_DEFINITIONS:
            raise ValueError(f"Unknown diagnostic question: {key}")

        if key not in known_facts:
            return key

        allowed_values = {
            option["value"]
            for option in QUESTION_DEFINITIONS[key]["options"]
        }

        if known_facts[key] not in allowed_values:
            raise ValueError(f"Stored answer is invalid for {key}.")

        return None

    if intent == "app_control":
        for key in (
            "affected_devices",
            "2.4GHz_home_wifi",
            "customer_reported_cloud_status",
        ):
            next_key = check_question(key)
            if next_key:
                return next_key

        return None

    if intent in (
        "alexa_voice_control",
        "google_home_voice_control",
    ):
        next_key = check_question("app_control_works")
        if next_key:
            return next_key

        if known_facts["app_control_works"] != "Yes":
            return None

        next_key = check_question("account_type")
        if next_key:
            return next_key

        if known_facts["account_type"] != "registered":
            return None

        return check_question("cloud_status")

    if intent == "cloud_remote_control":
        next_key = check_question("in_home_control")
        if next_key:
            return next_key

        if known_facts["in_home_control"] != "yes":
            return None

        next_key = check_question("away_from_home_control")
        if next_key:
            return next_key

        if known_facts["away_from_home_control"] != "no":
            return None

        return check_question("cloud_status")

    if intent == "pairing_setup":
        next_key = check_question("2.4 GHz home Wi-Fi available")
        if next_key:
            return next_key

        if known_facts["2.4 GHz home Wi-Fi available"] != "yes":
            return None

        next_key = check_question("Home Wi-Fi WPA/WPA2 security")
        if next_key:
            return next_key

        if known_facts["Home Wi-Fi WPA/WPA2 security"] != "yes":
            return None

        next_key = check_question("ST_Smart hotspot visible")
        if next_key:
            return next_key

        if known_facts["ST_Smart hotspot visible"] != "yes":
            return None

        return check_question("Phone connected to ST_Smart")

    raise ValueError("Unsupported diagnostic intent.")


def get_question_definition(question_key):
    """Return the customer-facing definition for a diagnostic question."""

    definition = QUESTION_DEFINITIONS.get(question_key)

    if definition is None:
        raise ValueError("Unknown diagnostic question.")

    return {
        "question_key": question_key,
        "question": definition["question"],
        "options": [
            dict(option)
            for option in definition["options"]
        ],
    }

def get_diagnostic_result(intent, known_facts):
    """Generate a diagnostic recommendation using existing decision engines."""

    if not isinstance(known_facts, dict):
        raise ValueError("Diagnostic facts must be provided as a dictionary.")

    next_question = get_next_question_key(intent, known_facts)

    if next_question is not None:
        raise ValueError("Diagnostic information is still missing.")

    diagnostic_answers = dict(known_facts)

    if intent == "app_control":
        recommendation = get_app_control_action(
            known_facts["affected_devices"],
            known_facts["2.4GHz_home_wifi"],
            known_facts["customer_reported_cloud_status"],
        )

        issue_type = "Sternet Smart app control / disabled device card"

    elif intent in ("alexa_voice_control", "google_home_voice_control"):
        app_answer = known_facts.get("app_control_works", "Not sure")

        app_control_works = {
            "Yes": True,
            "No": False,
            "Not sure": None,
        }.get(app_answer)

        assistant = (
            "alexa"
            if intent == "alexa_voice_control"
            else "google home"
        )

        recommendation = get_voice_control_action(
            app_control_works,
            known_facts.get("account_type", "unknown"),
            known_facts.get("cloud_status", "Unknown / Not visible"),
            assistant,
        )

        issue_type = (
            "Alexa voice control"
            if assistant == "alexa"
            else "Google Home voice control"
        )

    elif intent == "cloud_remote_control":
        recommendation = get_remote_control_action(
            known_facts.get("in_home_control", "unknown"),
            known_facts.get("away_from_home_control", "unknown"),
            known_facts.get("cloud_status", "Unknown / Not visible"),
        )

        issue_type = "Cloud remote control"

    elif intent == "pairing_setup":
        recommendation = get_pairing_action(
            known_facts["2.4 GHz home Wi-Fi available"],
            known_facts.get("Home Wi-Fi WPA/WPA2 security", "unknown"),
            known_facts.get("ST_Smart hotspot visible", "unknown"),
            known_facts.get("Phone connected to ST_Smart", "unknown"),
        )

        issue_type = "Sternet Smart device pairing"

    else:
        raise ValueError(f"Unsupported diagnostic intent: {intent}")

    return {
        "issue_type": issue_type,
        "diagnostic_answers": diagnostic_answers,
        "recommendation": recommendation,
    }