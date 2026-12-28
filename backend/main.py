from datetime import datetime, timezone
from uuid import uuid4
import json
import re
from pathlib import Path
from copy import deepcopy

from gemini_intent_classifier import classify_customer_message_gemini, IntentClassificationError
from conversation_state import (
    create_conversation,
    record_answer,
    record_question_asked,
    save_conversation,
    validate_information_keys,
    transition_conversation_status,
    load_conversation,
    ConversationStateError,
)

# SmartAssist AI
# Control-channel identification and first diagnostic workflow
class ConversationPersistenceError(Exception):
    """Raised when a conversation cannot be safely persisted."""

ISSUE_TYPES = {
    "1": "Sternet Smart app control / disabled device card",
    "2": "Cloud remote control from outside the home",
    "3": "Alexa voice control",
    "4": "Google Home voice control",
    "5": "Device pairing / setup",
    "6": "Not sure / multiple issues"
}

CLOUD_STATUS_OPTIONS = {
    "1": "Connected / Online",
    "2": "Disconnected / Offline (Cloud Unreachable)",
    "3": "Local / LAN Only",
    "4": "Reconnecting / Queued",
    "5": "Unknown / Not visible"
}


def get_next_action(cloud_status):
    """Choose the next diagnostic action using reported cloud status."""

    if cloud_status == "Connected / Online":
        return (
            "The app reports that cloud connectivity is online.\n"
            "Next: Ask whether other devices in the same account "
            "can be controlled.\n"
            "If the issue is isolated and Wi-Fi has been checked, "
            "consider the approved remove-and-re-add workflow.\n"
            "Do not assume the device is working just because "
            "the cloud status says Connected."
        )

    elif cloud_status == "Disconnected / Offline (Cloud Unreachable)":
        return (
            "The app reports that the device cloud connection "
            "is unreachable.\n"
            "Next: Investigate the device's connection to the "
            "customer's 2.4 GHz home Wi-Fi and its cloud path.\n"
            "A working home internet connection does not prove "
            "that this device is cloud-connected.\n"
            "Do not reset the device yet."
        )

    elif cloud_status == "Local / LAN Only":
        return (
            "The app reports Local / LAN Only.\n"
            "Next: Ask whether the device works when the customer "
            "is on the same home Wi-Fi but fails when away from home.\n"
            "Cloud connectivity is not confirmed by this status."
        )

    elif cloud_status == "Reconnecting / Queued":
        return (
            "The app reports that the device is reconnecting.\n"
            "Next: Wait briefly, refresh the status and ask the "
            "customer to check again.\n"
            "Do not immediately reset or re-pair the device."
        )

    else:
        return (
            "The cloud status is unknown or unavailable.\n"
            "Next: Ask the customer to report the exact status "
            "displayed in the Sternet Smart app.\n"
            "If it remains unclear, escalate to human support."
        )


def get_voice_control_action(app_control_works, account_type,
                             cloud_status, assistant):
    """-
    Determines the next diagnostic action for Alexa
    or Google Home voice-control complaints.
    """

    assistant = assistant.strip().lower()
    account_type = account_type.strip().lower()

    if assistant not in ("alexa", "google home"):
        return "Unknown voice assistant. Select Alexa or Google Home."

    if app_control_works is False:
        return (
            "App control is also failing.\n"
            "Diagnose the Sternet Smart app/device-control issue first.\n"
            "Do not start voice-assistant recovery until app control "
            "is understood."
        )

    if app_control_works is not True:
        return (
            "Confirm whether Sternet Smart app control works "
            "before starting voice troubleshooting."
        )

    if account_type == "guest":
        return (
            "Voice control requires a registered Sternet Smart account.\n"
            "Guest login is not eligible.\n"
            "Direct the customer to the approved account-support process.\n"
            "Never ask for passwords."
        )

    if account_type != "registered":
        return (
            "Account type is unclear.\n"
            "Ask whether the customer uses a registered Sternet Smart "
            "account or guest login.\n"
            "Do not request credentials."
        )

    if cloud_status == "Disconnected / Offline (Cloud Unreachable)":
        return (
            "The app reports that cloud connectivity is unreachable.\n"
            "Investigate the device connection to the 2.4 GHz home "
            "Wi-Fi and its cloud path.\n"
            "Do not unlink or reset yet."
        )

    elif cloud_status == "Local / LAN Only":
        return (
            "Cloud connectivity is not confirmed.\n"
            "Check local app control and whether the problem occurs "
            "when the customer is away from home.\n"
            "Do not assume this is a voice-provider issue."
        )

    elif cloud_status == "Reconnecting / Queued":
        return (
            "The device is reconnecting.\n"
            "Wait briefly, refresh the status and ask the customer "
            "to check again.\n"
            "Do not immediately reset or unlink the integration."
        )

    elif cloud_status == "Connected / Online":

        if assistant == "alexa":
            return (
                "Cloud status is reported as Connected / Online.\n"
                "This does not prove voice integration is healthy.\n"
                "Next: Use the approved Alexa-specific workflow "
                "to remove the Sternet Smart device from the Alexa "
                "app and rediscover it.\n"
                "Never ask for account passwords."
            )

        elif assistant == "google home":
            return (
                "Cloud status is reported as Connected / Online.\n"
                "The Google Home recovery flow is separate and "
                "has not yet been validated.\n"
                "Do not copy Alexa removal/rediscovery steps.\n"
                "Escalate or use a validated Google Home procedure."
            )

    return (
        "Cloud status is unknown or unavailable.\n"
        "Ask the customer to report the exact status displayed "
        "in the Sternet Smart app.\n"
        "Escalate if the status remains unclear."
    )




def run_voice_diagnostic(assistant, conversation=None):
    """Run voice diagnostics and generate a support handoff."""

    assistant = assistant.strip().lower()

    issue_type = (
        "Alexa voice control"
        if assistant == "alexa"
        else "Google Home voice control"
    )

    print("\n--- VOICE CONTROL DIAGNOSTICS ---")
    print(f"Selected assistant: {assistant.title()}")

    diagnostic_answers = {}

    saved_answers = (
        conversation.get("known_facts", {})
        if conversation is not None
        else {}
    )

        # Question 1: App control
    saved_app_control = saved_answers.get("app_control_works")

    app_control_options = {
        "Yes": True,
        "No": False,
        "Not sure": None
    }

    if saved_app_control is not None:
        if saved_app_control not in app_control_options:
            raise ValueError(
                "Stored app-control answer is invalid."
            )

        app_control = app_control_options[saved_app_control]

        print(
            "\nQ1. Previously recorded app-control status:",
            saved_app_control
        )

        diagnostic_answers["app_control_works"] = saved_app_control

    else:
        print("\nQ1. Does the device work in the Sternet Smart app?")
        print("1. Yes")
        print("2. No")
        print("3. Not sure")

        record_live_conversation_question(
            conversation,
            "app_control_works"
        )

        app_choice = input("Enter choice (1-3): ").strip()

        app_input_options = {
            "1": ("Yes", True),
            "2": ("No", False),
            "3": ("Not sure", None)
        }

        selected_answer = app_input_options.get(app_choice)

        if selected_answer is None:
            print("Invalid selection. Please restart the program.")
            return

        saved_app_control, app_control = selected_answer

        diagnostic_answers["app_control_works"] = saved_app_control

        record_live_conversation_answer(
            conversation,
            "app_control_works",
            saved_app_control
        )

    if app_control is not True:

        response = get_voice_control_action(
            app_control,
            "unknown",
            "Unknown / Not visible",
            assistant
        )

    else:
                # Question 2: Account eligibility
        account_type = saved_answers.get("account_type")

        if account_type is not None:
            if account_type not in ("registered", "guest", "unknown"):
                raise ValueError(
                    "Stored account-type answer is invalid."
                )

            print("\nQ2. Previously recorded account type:", account_type)

        else:
            print("\nQ2. What type of Sternet Smart account do you use?")
            print("1. Registered account")
            print("2. Guest login")
            print("3. Not sure")

            record_live_conversation_question(
                conversation,
                "account_type"
            )

            account_choice = input("Enter choice (1-3): ").strip()

            account_options = {
                "1": "registered",
                "2": "guest",
                "3": "unknown"
            }

            account_type = account_options.get(account_choice)

            if account_type is None:
                print("Invalid selection. Please restart the program.")
                return

            record_live_conversation_answer(
                conversation,
                "account_type",
                account_type
            )

        diagnostic_answers["account_type"] = account_type

        if account_type != "registered":

            response = get_voice_control_action(
                True,
                account_type,
                "Unknown / Not visible",
                assistant
            )

        else:
                       # Question 3: Exact cloud status
            cloud_status = saved_answers.get("cloud_status")

            if cloud_status is not None:
                if cloud_status not in CLOUD_STATUS_OPTIONS.values():
                    raise ValueError(
                        "Stored cloud-status answer is invalid."
                    )

                print(
                    "\nQ3. Previously recorded cloud status:",
                    cloud_status
                )

            else:
                print(
                    "\nQ3. What cloud status does the Sternet Smart app show?"
                )

                for number, status in CLOUD_STATUS_OPTIONS.items():
                    print(f"{number}. {status}")

                record_live_conversation_question(
                    conversation,
                    "cloud_status"
                )

                cloud_choice = input("Enter choice (1-5): ").strip()

                cloud_status = CLOUD_STATUS_OPTIONS.get(cloud_choice)

                if cloud_status is None:
                    print("Invalid selection. Please restart the program.")
                    return

                record_live_conversation_answer(
                    conversation,
                    "cloud_status",
                    cloud_status
                )

            diagnostic_answers["cloud_status"] = cloud_status

            response = get_voice_control_action(
                app_control,
                account_type,
                cloud_status,
                assistant
            )

    print("\nRECOMMENDED NEXT ACTION")
    print("-" * 50)
    print(response)
    print("-" * 50)

    # Generate support summary for both providers.
    run_support_handoff(
        issue_type,
        diagnostic_answers,
        response,
        conversation=conversation
    )


def get_app_control_action(affected_devices, wifi_24ghz, cloud_status):
    """
    Determines the next action for a disabled device card.

    affected_devices: one / multiple
    wifi_24ghz: yes / no / unknown
    cloud_status: exact customer-reported app status
    """

    affected_devices = affected_devices.strip().lower()
    wifi_24ghz = wifi_24ghz.strip().lower()

    valid_statuses = set(CLOUD_STATUS_OPTIONS.values())

    if affected_devices not in ("one", "multiple"):
        return "Clarify whether one device or multiple devices are affected."

    if wifi_24ghz not in ("yes", "no", "unknown"):
        return "Clarify whether the required 2.4 GHz home Wi-Fi is available."

    if cloud_status not in valid_statuses:
        return (
            "Cloud status is unknown or unavailable.\n"
            "Ask the customer to report the exact status displayed "
            "in the Sternet Smart app.\n"
            "Escalate if it remains unclear."
        )

    # Branch 1: Device is still reconnecting
    if cloud_status == "Reconnecting / Queued":
        return (
            "The app reports that the device is reconnecting.\n"
            "Next: Wait briefly, refresh the status and ask the customer "
            "to check again.\n"
            "Do not immediately reset or re-pair the device."
        )

    # Branch 2: Cloud is unreachable
    if cloud_status == "Disconnected / Offline (Cloud Unreachable)":

        if wifi_24ghz == "no":
            return (
                "The required 2.4 GHz home Wi-Fi connection is not confirmed.\n"
                "Next: Check that the device is configured to use the "
                "secured 2.4 GHz home Wi-Fi network.\n"
                "Never ask the customer to share their Wi-Fi password.\n"
                "Do not reset the device yet."
            )

        if wifi_24ghz == "unknown":
            return (
                "The 2.4 GHz home Wi-Fi connection has not been confirmed.\n"
                "Next: Ask the customer to check whether the router's "
                "2.4 GHz network is available.\n"
                "Do not reset the device yet."
            )

        return (
            "The app reports that cloud connectivity is unreachable, "
            "although 2.4 GHz Wi-Fi availability is reported.\n"
            "Next: Investigate the device's router connection and cloud path.\n"
            "Check whether other devices are affected.\n"
            "Do not assume general internet access proves this device "
            "is cloud-connected.\n"
            "Do not reset yet."
        )

    # Branch 3: Local network only
    if cloud_status == "Local / LAN Only":

        if wifi_24ghz != "yes":
            return (
                "Cloud connectivity is not confirmed, and 2.4 GHz "
                "home Wi-Fi availability is uncertain or unavailable.\n"
                "Next: Verify the home Wi-Fi setup before further "
                "device troubleshooting.\n"
                "Do not reset yet."
            )

        return (
            "The app reports Local / LAN Only.\n"
            "Next: Ask whether the device responds when the phone "
            "is connected to the same home Wi-Fi.\n"
            "Compare in-home behavior with away-from-home behavior.\n"
            "Cloud connectivity is not confirmed by this status.\n"
            "Escalate if the disabled app card remains unresolved."
        )

    # Branch 4: Cloud status is unknown
    if cloud_status == "Unknown / Not visible":
        return (
            "The cloud status is unknown or unavailable.\n"
            "Next: Ask the customer to report the exact status "
            "displayed in the Sternet Smart app.\n"
            "Escalate if it remains unclear.\n"
            "Do not recommend a reset based on an unknown status."
        )

    # Branch 5: App reports cloud connected
    if cloud_status == "Connected / Online":

        if wifi_24ghz != "yes":
            return (
                "The app reports Connected / Online, but the 2.4 GHz "
                "home Wi-Fi requirement has not been confirmed.\n"
                "Next: Verify the applicable home Wi-Fi setup "
                "before proceeding."
            )

        if affected_devices == "multiple":
            return (
                "Multiple devices are affected.\n"
                "Next: Investigate the shared Wi-Fi, account or app "
                "connectivity path with support.\n"
                "Do not remove or reset all devices as a first step."
            )

        return (
            "The app reports Connected / Online and only one device "
            "is affected.\n"
            "Next: Consider the approved remove-and-re-add workflow "
            "for the affected device after explaining that setup "
            "may be required again.\n"
            "If unresolved, identify the exact product model and "
            "retrieve its approved reset/re-pair procedure.\n"
            "Reset is a last resort and requires customer confirmation."
        )

    return "The diagnostic condition is not recognized. Escalate to support."


def get_remote_control_action(
    home_control_works,
    away_control_works,
    cloud_status
):
    """
    Diagnose cloud-based remote-control complaints.

    home_control_works: yes / no / unknown
    away_control_works: yes / no / unknown
    cloud_status: exact customer-reported cloud status
    """

    home_control_works = home_control_works.strip().lower()
    away_control_works = away_control_works.strip().lower()

    if home_control_works not in ("yes", "no", "unknown"):
        return "Clarify whether the device works inside the home."

    if home_control_works == "no":
        return (
            "The device also fails when the customer is at home.\n"
            "This is not yet an away-from-home-only issue.\n"
            "Diagnose the Sternet Smart app/device-control path first.\n"
            "Do not assume cloud remote control is the root cause."
        )

    if home_control_works == "unknown":
        return (
            "Confirm whether the device can be controlled "
            "while the customer is on the same home Wi-Fi."
        )

    if away_control_works not in ("yes", "no", "unknown"):
        return "Clarify whether control works when the customer is away."

    if away_control_works == "yes":
        return (
            "Away-from-home control currently works.\n"
            "The reported problem is not reproduced in this check.\n"
            "Ask whether the issue is intermittent and when it last occurred.\n"
            "Do not recommend a reset."
        )

    if away_control_works == "unknown":
        return (
            "Away-from-home behavior has not been confirmed.\n"
            "Ask the customer to test control while the phone "
            "is not connected to the home Wi-Fi.\n"
            "Do not recommend a reset yet."
        )

    valid_statuses = set(CLOUD_STATUS_OPTIONS.values())

    if cloud_status not in valid_statuses:
        return (
            "Cloud status is unknown or unavailable.\n"
            "Ask the customer to report the exact status displayed "
            "in the Sternet Smart app.\n"
            "Escalate if it remains unclear."
        )

    if cloud_status == "Disconnected / Offline (Cloud Unreachable)":
        return (
            "The app reports that cloud connectivity is unreachable.\n"
            "Home control works, but away-from-home control fails.\n"
            "Next: Investigate the device connection to the "
            "2.4 GHz home Wi-Fi and its cloud path.\n"
            "Do not assume general internet access proves "
            "this device is cloud-connected.\n"
            "Do not reset the device yet."
        )

    elif cloud_status == "Local / LAN Only":
        return (
            "The app reports Local / LAN Only.\n"
            "Local control works, but cloud connectivity is not confirmed.\n"
            "Next: Record the in-home and away-from-home behavior "
            "and escalate for further cloud investigation.\n"
            "Do not assume a confirmed root cause."
        )

    elif cloud_status == "Reconnecting / Queued":
        return (
            "The app reports that the device is reconnecting.\n"
            "Next: Wait briefly, refresh the status and ask the "
            "customer to test away-from-home control again.\n"
            "Do not immediately reset the device."
        )

    elif cloud_status == "Connected / Online":
        return (
            "The app reports Connected / Online, but "
            "away-from-home control still fails.\n"
            "Next: Confirm the phone is not connected to the "
            "home Wi-Fi during the test and retry once.\n"
            "If the issue persists, escalate for investigation "
            "of the remote-control path.\n"
            "Do not assume the cloud status proves remote control works."
        )

    else:
        return (
            "The cloud status is unknown or unavailable.\n"
            "Ask the customer to report the exact status displayed "
            "in the Sternet Smart app.\n"
            "Escalate if it remains unclear."
        )


def run_app_control_diagnostic(conversation=None):
    """Guide a customer through disabled device-card diagnostics."""

    print("\n--- APP CONTROL DIAGNOSTICS ---")

        # Question 1: Number of affected devices
    saved_answers = (
        conversation.get("known_facts", {})
        if conversation is not None
        else {}
    )

    affected_devices = saved_answers.get("affected_devices")

    if affected_devices is not None:
        if affected_devices not in ("one", "multiple"):
            raise ValueError(
                "Stored affected-device answer is invalid."
            )

        print(
            "\nQ1. Previously recorded affected devices:",
            affected_devices
        )

    else:
        print("\nQ1. How many devices are affected?")
        print("1. Only one device")
        print("2. Multiple devices")

        record_live_conversation_question(
            conversation,
            "affected_devices"
        )

        device_choice = input("Enter choice (1-2): ").strip()

        affected_devices = {
            "1": "one",
            "2": "multiple"
        }.get(device_choice)

        if affected_devices is None:
            print("Invalid choice. Please restart the program.")
            return

        record_live_conversation_answer(
            conversation,
            "affected_devices",
            affected_devices
        )

        # Question 2: 2.4 GHz home Wi-Fi
    wifi_status = saved_answers.get("2.4GHz_home_wifi")

    if wifi_status is not None:
        if wifi_status not in ("yes", "no", "unknown"):
            raise ValueError(
                "Stored Wi-Fi answer is invalid."
            )

        print("\nQ2. Previously recorded 2.4 GHz Wi-Fi status:", wifi_status)

    else:
        print("\nQ2. Is your device connected to the 2.4 GHz home Wi-Fi?")
        print("1. Yes")
        print("2. No")
        print("3. Not sure")

        record_live_conversation_question(
            conversation,
            "2.4GHz_home_wifi"
        )

        wifi_choice = input("Enter choice (1-3): ").strip()

        wifi_status = {
            "1": "yes",
            "2": "no",
            "3": "unknown"
        }.get(wifi_choice)

        if wifi_status is None:
            print("Invalid choice. Please restart the program.")
            return

        record_live_conversation_answer(
            conversation,
            "2.4GHz_home_wifi",
            wifi_status
        )

        # Question 3: Exact cloud status reported by the customer
    cloud_status = saved_answers.get(
        "customer_reported_cloud_status"
    )

    if cloud_status is not None:
        if cloud_status not in CLOUD_STATUS_OPTIONS.values():
            raise ValueError(
                "Stored cloud-status answer is invalid."
            )

        print("\nQ3. Previously recorded cloud status:", cloud_status)

    else:
        print("\nQ3. What cloud status does the Sternet Smart app show?")

        for number, status in CLOUD_STATUS_OPTIONS.items():
            print(f"{number}. {status}")

        record_live_conversation_question(
            conversation,
            "customer_reported_cloud_status"
        )

        cloud_choice = input("Enter choice (1-5): ").strip()

        cloud_status = CLOUD_STATUS_OPTIONS.get(cloud_choice)

        if cloud_status is None:
            print("Invalid choice. Please restart the program.")
            return

        record_live_conversation_answer(
            conversation,
            "customer_reported_cloud_status",
            cloud_status
        )

    # Run the deterministic diagnostic engine
    response = get_app_control_action(
        affected_devices,
        wifi_status,
        cloud_status
    )

    
    print("\nRECOMMENDED NEXT ACTION")
    print("-" * 50)
    print(response)
    print("-" * 50)

    # Store the diagnostic answers for support.
    diagnostic_answers = {
        "affected_devices": affected_devices,
        "2.4GHz_home_wifi": wifi_status,
        "customer_reported_cloud_status": cloud_status
    }

    # Ask whether the issue was resolved.
    run_support_handoff(
        "Sternet Smart app control / disabled device card",
        diagnostic_answers,
        response,
        conversation=conversation
    )




def run_remote_control_diagnostic(conversation=None):
    """Run remote-control diagnostics and generate a support summary."""

    print("\n--- CLOUD REMOTE CONTROL DIAGNOSTICS ---")

    diagnostic_answers = {}

    saved_answers = (
        conversation.get("known_facts", {})
        if conversation is not None
        else {}
    )

        # Question 1: In-home control
    home_status = saved_answers.get("in_home_control")

    if home_status is not None:
        if home_status not in ("yes", "no", "unknown"):
            raise ValueError(
                "Stored in-home control answer is invalid."
            )

        print("\nQ1. Previously recorded in-home control:", home_status)

    else:
        print(
            "\nQ1. Can you control the light while connected to home Wi-Fi?"
        )
        print("1. Yes")
        print("2. No")
        print("3. Not sure")

        record_live_conversation_question(
            conversation,
            "in_home_control"
        )

        home_choice = input("Enter choice (1-3): ").strip()

        home_options = {
            "1": "yes",
            "2": "no",
            "3": "unknown"
        }

        home_status = home_options.get(home_choice)

        if home_status is None:
            print("Invalid selection. Please restart the program.")
            return

        record_live_conversation_answer(
            conversation,
            "in_home_control",
            home_status
        )

    diagnostic_answers["in_home_control"] = home_status

    # If home control also fails, diagnose that path first.
    if home_status != "yes":

        response = get_remote_control_action(
            home_status,
            "unknown",
            "Unknown / Not visible"
        )

    else:
                # Question 2: Away-from-home control
        away_status = saved_answers.get(
            "away_from_home_control"
        )

        if away_status is not None:
            if away_status not in ("yes", "no", "unknown"):
                raise ValueError(
                    "Stored away-from-home answer is invalid."
                )

            print(
                "\nQ2. Previously recorded away-from-home control:",
                away_status
            )

        else:
            print("\nQ2. Can you control the light when away from home?")
            print("1. Yes")
            print("2. No")
            print("3. Not sure")

            record_live_conversation_question(
                conversation,
                "away_from_home_control"
            )

            away_choice = input("Enter choice (1-3): ").strip()

            away_options = {
                "1": "yes",
                "2": "no",
                "3": "unknown"
            }

            away_status = away_options.get(away_choice)

            if away_status is None:
                print("Invalid selection. Please restart the program.")
                return

            record_live_conversation_answer(
                conversation,
                "away_from_home_control",
                away_status
            )

        diagnostic_answers["away_from_home_control"] = away_status

        if away_status != "no":

            response = get_remote_control_action(
                home_status,
                away_status,
                "Unknown / Not visible"
            )

        else:
            # Question 3: Exact customer-reported cloud status
            cloud_status = saved_answers.get("cloud_status")

            if cloud_status is not None:
                if cloud_status not in CLOUD_STATUS_OPTIONS.values():
                    raise ValueError(
                        "Stored cloud-status answer is invalid."
                    )

                print(
                    "\nQ3. Previously recorded cloud status:",
                    cloud_status
                )

            else:
                print(
                    "\nQ3. What cloud status does the Sternet Smart app show?"
                )

                for number, status in CLOUD_STATUS_OPTIONS.items():
                    print(f"{number}. {status}")

                record_live_conversation_question(
                    conversation,
                    "cloud_status"
                )

                cloud_choice = input("Enter choice (1-5): ").strip()

                cloud_status = CLOUD_STATUS_OPTIONS.get(cloud_choice)

                if cloud_status is None:
                    print("Invalid selection. Please restart the program.")
                    return

                record_live_conversation_answer(
                    conversation,
                    "cloud_status",
                    cloud_status
                )

            diagnostic_answers["cloud_status"] = cloud_status

            response = get_remote_control_action(
                home_status,
                away_status,
                cloud_status
            )

    print("\nRECOMMENDED NEXT ACTION")
    print("-" * 50)
    print(response)
    print("-" * 50)

    # Generate the support handoff.
    run_support_handoff(
        "Cloud remote control from outside the home",
        diagnostic_answers,
        response,
        conversation=conversation
    )



def get_pairing_action(
    wifi_24ghz,
    wifi_secured,
    hotspot_visible,
    phone_connected_to_hotspot
):
    """
    Determine the next action during device pairing.

    All inputs: yes / no / unknown
    """

    wifi_24ghz = wifi_24ghz.strip().lower()
    wifi_secured = wifi_secured.strip().lower()
    hotspot_visible = hotspot_visible.strip().lower()
    phone_connected_to_hotspot = (
        phone_connected_to_hotspot.strip().lower()
    )

    answers = (
        wifi_24ghz,
        wifi_secured,
        hotspot_visible,
        phone_connected_to_hotspot
    )

    if any(answer not in ("yes", "no", "unknown") for answer in answers):
        return "One or more pairing answers are invalid. Please clarify."

    # Step 1: Confirm the customer's home Wi-Fi band.
    if wifi_24ghz == "no":
        return (
            "A suitable 2.4 GHz home Wi-Fi network is not confirmed.\n"
            "The product requires 2.4 GHz Wi-Fi for pairing and "
            "full capabilities.\n"
            "ST_Smart is only the temporary device hotspot; "
            "it is not a replacement for the home Wi-Fi network."
        )

    if wifi_24ghz == "unknown":
        return (
            "The home Wi-Fi band is unknown.\n"
            "Ask the customer to confirm that a 2.4 GHz home "
            "Wi-Fi network is available before continuing."
        )

    # Step 2: Confirm home Wi-Fi security.
    if wifi_secured == "no":
        return (
            "The supplied general pairing guide specifies a secured "
            "WPA/WPA2 home Wi-Fi network and says open networks "
            "are not supported.\n"
            "Ask the customer to use a supported secured network.\n"
            "Never request the Wi-Fi password in chat."
        )

    if wifi_secured == "unknown":
        return (
            "Home Wi-Fi security is not confirmed.\n"
            "Ask the customer to check whether the home network "
            "uses the supported WPA/WPA2 security described "
            "in the supplied pairing guide."
        )

    # Step 3: Check whether the device hotspot appears.
    if hotspot_visible == "no":
        return (
            "The temporary ST_Smart device hotspot is not visible.\n"
            "Check whether the product is powered on and in its "
            "blinking/pairing state.\n"
            "Use only the approved pairing instructions for "
            "the exact product model.\n"
            "Do not recommend an unverified reset sequence."
        )

    if hotspot_visible == "unknown":
        return (
            "The temporary ST_Smart hotspot has not been confirmed.\n"
            "Ask the customer to check the phone's Wi-Fi list "
            "for the device hotspot."
        )

    # Step 4: Check the temporary phone-to-device connection.
    if phone_connected_to_hotspot == "no":
        return (
            "The ST_Smart hotspot is visible but the phone "
            "is not connected to it.\n"
            "When prompted by the Sternet Smart app, connect "
            "the phone temporarily to ST_Smart.\n"
            "Then return to the app to continue setup."
        )

    if phone_connected_to_hotspot == "unknown":
        return (
            "The phone's connection to the device hotspot "
            "is not confirmed.\n"
            "Check whether the phone connected to ST_Smart "
            "when prompted by the app."
        )

    # Step 5: Guide the customer to the home network.
    return (
        "The temporary ST_Smart connection is confirmed.\n"
        "Next: Return to the Sternet Smart app and select "
        "the customer's secured 2.4 GHz home Wi-Fi network.\n"
        "Enter the Wi-Fi password directly in the app, "
        "never in SmartAssist chat.\n"
        "Wait for configuration to complete and confirm "
        "whether the device appears in the app dashboard."
    )




def run_pairing_diagnostic(conversation=None):
    """Run pairing diagnostics and generate a support handoff."""

    print("\n--- DEVICE PAIRING DIAGNOSTICS ---")

    diagnostic_answers = {}

    saved_answers = (
        conversation.get("known_facts", {})
        if conversation is not None
        else {}
    )

    answer_options = {
        "1": "yes",
        "2": "no",
        "3": "unknown"
    }

        # Question 1: Home Wi-Fi band
    wifi_24ghz = saved_answers.get(
        "2.4 GHz home Wi-Fi available"
    )

    if wifi_24ghz is not None:
        if wifi_24ghz not in answer_options.values():
            raise ValueError(
                "Stored home Wi-Fi answer is invalid."
            )

        print("\nQ1. Previously recorded home Wi-Fi status:", wifi_24ghz)

    else:
        print("\nQ1. Is a 2.4 GHz home Wi-Fi network available?")
        print("1. Yes")
        print("2. No")
        print("3. Not sure")

        record_live_conversation_question(
            conversation,
            "2.4 GHz home Wi-Fi available"
        )

        wifi_choice = input("Enter choice (1-3): ").strip()
        wifi_24ghz = answer_options.get(wifi_choice)

        if wifi_24ghz is None:
            print("Invalid choice. Please restart the program.")
            return

        record_live_conversation_answer(
            conversation,
            "2.4 GHz home Wi-Fi available",
            wifi_24ghz
        )

    diagnostic_answers["2.4 GHz home Wi-Fi available"] = wifi_24ghz

    wifi_secured = "unknown"
    hotspot_visible = "unknown"
    phone_connected = "unknown"

        # Question 2: Home Wi-Fi security
    wifi_secured = "unknown"

    if wifi_24ghz == "yes":

        wifi_secured = saved_answers.get(
            "Home Wi-Fi WPA/WPA2 security"
        )

        if wifi_secured is not None:
            if wifi_secured not in answer_options.values():
                raise ValueError(
                    "Stored Wi-Fi security answer is invalid."
                )

            print(
                "\nQ2. Previously recorded Wi-Fi security:",
                wifi_secured
            )

        else:
            print("\nQ2. Does your home Wi-Fi use WPA/WPA2 security?")
            print("1. Yes")
            print("2. No")
            print("3. Not sure")

            record_live_conversation_question(
                conversation,
                "Home Wi-Fi WPA/WPA2 security"
            )

            security_choice = input("Enter choice (1-3): ").strip()
            wifi_secured = answer_options.get(security_choice)

            if wifi_secured is None:
                print("Invalid choice. Please restart the program.")
                return

            record_live_conversation_answer(
                conversation,
                "Home Wi-Fi WPA/WPA2 security",
                wifi_secured
            )

        diagnostic_answers[
            "Home Wi-Fi WPA/WPA2 security"
        ] = wifi_secured

        # Question 3: Device hotspot visibility
    hotspot_visible = "unknown"

    if wifi_24ghz == "yes" and wifi_secured == "yes":

        hotspot_visible = saved_answers.get(
            "ST_Smart hotspot visible"
        )

        if hotspot_visible is not None:
            if hotspot_visible not in answer_options.values():
                raise ValueError(
                    "Stored hotspot visibility answer is invalid."
                )

            print(
                "\nQ3. Previously recorded ST_Smart hotspot visibility:",
                hotspot_visible
            )

        else:
            print("\nQ3. Can you see the temporary ST_Smart Wi-Fi hotspot?")
            print("1. Yes")
            print("2. No")
            print("3. Not sure")

            record_live_conversation_question(
                conversation,
                "ST_Smart hotspot visible"
            )

            hotspot_choice = input("Enter choice (1-3): ").strip()
            hotspot_visible = answer_options.get(hotspot_choice)

            if hotspot_visible is None:
                print("Invalid choice. Please restart the program.")
                return

            record_live_conversation_answer(
                conversation,
                "ST_Smart hotspot visible",
                hotspot_visible
            )

        diagnostic_answers[
            "ST_Smart hotspot visible"
        ] = hotspot_visible

        # Question 4: Phone-to-device connection
    phone_connected = "unknown"

    if hotspot_visible == "yes":

        phone_connected = saved_answers.get(
            "Phone connected to ST_Smart"
        )

        if phone_connected is not None:
            if phone_connected not in answer_options.values():
                raise ValueError(
                    "Stored phone-connection answer is invalid."
                )

            print(
                "\nQ4. Previously recorded phone connection:",
                phone_connected
            )

        else:
            print("\nQ4. Has your phone connected to ST_Smart when prompted?")
            print("1. Yes")
            print("2. No")
            print("3. Not sure")

            record_live_conversation_question(
                conversation,
                "Phone connected to ST_Smart"
            )

            connection_choice = input("Enter choice (1-3): ").strip()
            phone_connected = answer_options.get(connection_choice)

            if phone_connected is None:
                print("Invalid choice. Please restart the program.")
                return

            record_live_conversation_answer(
                conversation,
                "Phone connected to ST_Smart",
                phone_connected
            )

        diagnostic_answers[
            "Phone connected to ST_Smart"
        ] = phone_connected

    # Run the pairing diagnostic engine
    response = get_pairing_action(
        wifi_24ghz,
        wifi_secured,
        hotspot_visible,
        phone_connected
    )

    print("\nRECOMMENDED NEXT ACTION")
    print("-" * 50)
    print(response)
    print("-" * 50)

    # Generate support summary
    run_support_handoff(
        "Sternet Smart device pairing / setup",
        diagnostic_answers,
        response,
        conversation=conversation
    )

SENSITIVE_FIELD_PATTERN = re.compile(
    r"(?<![A-Za-z0-9])"
    r"(?:password|passcode|passphrase|credential|secret|"
    r"client[_\s-]?secret|"
    r"(?:api|access|refresh|session|auth|bearer|id)"
    r"[_\s-]?token|"
    r"authorization(?:[_\s-]?header)?|"
    r"cookie|set-cookie)"
    r"(?![A-Za-z0-9])",
    re.IGNORECASE
)

CREDENTIAL_VALUE_PATTERN = re.compile(
    r"(?<![A-Za-z0-9])"
    r"((?:wi[\s_-]?fi[\s_-]+|network[\s_-]+)?password|"
    r"passcode|passphrase|credential|secret|"
    r"client[_\s-]?secret|"
    r"(?:api|access|refresh|session|auth|bearer|id)"
    r"[_\s-]?token|api[_\s-]?key|"
    r"authorization(?:[_\s-]?header)?|"
    r"cookie|set-cookie)"
    r"(?![A-Za-z0-9])"
    r"\s*(?:is\s+|[:=]\s*)"
    r'(?:"[^"]*"|\'[^\']*\'|Bearer\s+\S+|[^\s,;]+)',
    re.IGNORECASE
)


def redact_sensitive_text(value):
    """Redact recognizable credentials from support text."""

    text = str(value)

    return CREDENTIAL_VALUE_PATTERN.sub(
        lambda match: f"{match.group(1)}: [REDACTED]",
        text
    )


def sanitize_support_answer(question, answer):
    """Protect credential answers before support-case storage."""

    if SENSITIVE_FIELD_PATTERN.search(str(question)):
        return "[REDACTED]"

    return redact_sensitive_text(answer)

def persist_conversation_with_support_case(
    conversation,
    diagnostic_answers,
    case_id,
    final_status
):
    """Save diagnostic answers, link the case and update lifecycle."""

    for question, answer in diagnostic_answers.items():
        normalized_question = validate_information_keys([question])[0]
        safe_answer = sanitize_support_answer(question, answer)

        if (
            conversation["known_facts"].get(normalized_question)
            == safe_answer.strip()
        ):
            continue

        record_answer(
            conversation,
            question,
            answer,
            "customer",
            sanitize_support_answer
        )

    conversation["case_id"] = case_id

    # Transition only after all diagnostic answers are recorded.
    transition_conversation_status(
        conversation,
        final_status
    )

    save_conversation(
        conversation,
        sanitize_support_answer
    )

def record_live_conversation_question(conversation, question_key):
    """Record a question and safely roll back if persistence fails."""

    if conversation is None:
        return

    if not isinstance(conversation, dict):
        raise ConversationPersistenceError(
            "Invalid conversation state."
        )

    previous_state = deepcopy(conversation)

    try:
        record_question_asked(conversation, question_key)

        save_conversation(
            conversation,
            sanitize_support_answer
        )

    except Exception as error:
        conversation.clear()
        conversation.update(previous_state)

        raise ConversationPersistenceError(
            "Diagnostic question could not be saved. "
            "The previous conversation state has been restored."
        ) from error


def record_live_conversation_answer(conversation, question_key, answer):
    """Record an answer and safely roll back if persistence fails."""

    if conversation is None:
        return

    if not isinstance(conversation, dict):
        raise ConversationPersistenceError(
            "Invalid conversation state."
        )

    previous_state = deepcopy(conversation)

    try:
        record_answer(
            conversation,
            question_key,
            answer,
            "customer",
            sanitize_support_answer
        )

        save_conversation(
            conversation,
            sanitize_support_answer
        )

    except Exception as error:
        # Restore the last known in-memory state.
        conversation.clear()
        conversation.update(previous_state)

        raise ConversationPersistenceError(
            "Customer answer could not be saved. "
            "The previous conversation state has been restored."
        ) from error

def build_support_summary(
    issue_type,
    diagnostic_answers,
    recommendation,
    action_attempted,
    resolution_status,
    mandatory_escalation=False
  ):
    """Generate a uniquely identified SmartAssist support case."""

    if not isinstance(diagnostic_answers, dict):
        raise TypeError("Diagnostic answers must be a dictionary.")

    resolution_status = str(resolution_status).strip().lower()

    valid_statuses = ("resolved", "unresolved", "unsure")

    if resolution_status not in valid_statuses:
        raise ValueError(
            "Resolution status must be resolved, unresolved or unsure."
        )

    cleaned_answers = {}

    for question, answer in diagnostic_answers.items():
        question = redact_sensitive_text(
            str(question).strip()
        )

        answer = sanitize_support_answer(
            question,
            answer
        )

        if question and answer:
            cleaned_answers[question] = answer

    issue_type = redact_sensitive_text(str(issue_type).strip())

    recommendation = redact_sensitive_text(
        str(recommendation).strip()
    )

    action_attempted = redact_sensitive_text(
        str(action_attempted).strip()
    )

    if not issue_type:
        raise ValueError("Issue type cannot be empty.")

    if not recommendation:
        raise ValueError("Recommendation cannot be empty.")

    if not action_attempted:
        action_attempted = "Not recorded"

    case_id = f"SA-{uuid4().hex[:8].upper()}"

    created_at_utc = datetime.now(
        timezone.utc
    ).isoformat(timespec="seconds")

    if not isinstance(mandatory_escalation, bool):
        raise TypeError("Mandatory escalation must be a Boolean.")

    follow_up_required = (
        mandatory_escalation
        or resolution_status != "resolved"
    )

    case_status = (
        "Needs human support review"
        if follow_up_required
        else "Resolved"
    )

    return {
        "case_id": case_id,
        "created_at_utc": created_at_utc,
        "issue_type": issue_type,
        "diagnostic_answers": cleaned_answers,
        "recommended_next_action": recommendation,
        "action_attempted": action_attempted,
        "resolution_status": resolution_status,
        "case_status": case_status,
        "support_follow_up_required": follow_up_required,
        "mandatory_escalation": mandatory_escalation
    }


def save_support_case(summary, output_dir=None):
    """Save a support case as a JSON file."""

    if not isinstance(summary, dict):
        raise TypeError("Support summary must be a dictionary.")

    case_id = str(summary.get("case_id", "")).strip()

    # Validate the generated case ID before using it as a filename.
    if not re.fullmatch(r"SA-[A-F0-9]{8}", case_id):
        raise ValueError("Invalid support case ID.")

    required_fields = [
        "created_at_utc",
        "issue_type",
        "diagnostic_answers",
        "recommended_next_action",
        "action_attempted",
        "resolution_status",
        "case_status",
        "support_follow_up_required"
    ]

    missing_fields = [
        field for field in required_fields
        if field not in summary
    ]

    if missing_fields:
        raise ValueError(
            f"Missing support case fields: {missing_fields}"
        )

    # Keep exported support records separate from source code.
    if output_dir is None:
        output_dir = Path(__file__).resolve().parent / "support_cases"
    else:
        output_dir = Path(output_dir)

    output_dir.mkdir(parents=True, exist_ok=True)

    file_path = output_dir / f"{case_id}.json"
    temporary_path = Path(str(file_path) + ".tmp")

    # Never overwrite an existing support case.
    if file_path.exists():
        raise FileExistsError(
            f"Support case already exists: {case_id}"
        )

    try:
        with temporary_path.open("w", encoding="utf-8") as file:
            json.dump(
                summary,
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

def load_support_case(case_id, input_dir=None):
    """Load and validate an existing support-case JSON record."""

    if not isinstance(case_id, str) or not re.fullmatch(
        r"SA-[A-F0-9]{8}", case_id
    ):
        raise ValueError("Invalid support case ID.")

    directory = (
        Path(input_dir)
        if input_dir is not None
        else Path(__file__).resolve().parent / "support_cases"
    )

    file_path = directory / f"{case_id}.json"

    if not file_path.is_file():
        raise FileNotFoundError(
            f"Support case not found: {case_id}"
        )

    try:
        with file_path.open("r", encoding="utf-8") as file:
            summary = json.load(file)

    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise ValueError(
            "Support case contains invalid or corrupted JSON."
        ) from error

    if not isinstance(summary, dict):
        raise ValueError("Invalid support case structure.")

    if summary.get("case_id") != case_id:
        raise ValueError("Support case ID mismatch.")

    required_fields = {
        "created_at_utc",
        "issue_type",
        "diagnostic_answers",
        "recommended_next_action",
        "action_attempted",
        "resolution_status",
        "case_status",
        "support_follow_up_required",
    }

    if not required_fields.issubset(summary):
        raise ValueError("Support case is missing required fields.")

    if not isinstance(summary["diagnostic_answers"], dict):
        raise ValueError("Invalid support-case diagnostic answers.")

    # Linkage metadata is optional for legacy support cases.
    conversation_id = summary.get("conversation_id")

    if conversation_id is not None:
        if not isinstance(conversation_id, str) or not re.fullmatch(
            r"CONV-[A-F0-9]{12}", conversation_id
        ):
            raise ValueError("Invalid support-case conversation ID.")

    linkage_status = summary.get("linkage_status")

    if linkage_status is not None:
        if linkage_status not in {"pending", "linked"}:
            raise ValueError("Invalid support-case linkage status.")

        if conversation_id is None:
            raise ValueError(
                "Linkage status requires a conversation ID."
            )

    return summary

def list_pending_support_cases(input_dir=None):
    """Return IDs of valid support cases awaiting conversation linkage."""

    directory = (
        Path(input_dir)
        if input_dir is not None
        else Path(__file__).resolve().parent / "support_cases"
    )

    if not directory.exists():
        return []

    if not directory.is_dir():
        raise ValueError("Support-case path must be a directory.")

    pending_ids = []

    for file_path in sorted(directory.glob("SA-*.json")):
        case_id = file_path.stem

        if not re.fullmatch(r"SA-[A-F0-9]{8}", case_id):
            continue

        # Use the existing loader to validate every candidate.
        summary = load_support_case(case_id, directory)

        if summary.get("linkage_status") == "pending":
            pending_ids.append(case_id)

    return pending_ids

def recover_all_pending_support_cases(
    support_case_dir=None,
    conversation_dir=None
):
    """Recover pending support cases independently."""

    directory = (
        Path(support_case_dir)
        if support_case_dir is not None
        else Path(__file__).resolve().parent / "support_cases"
    )

    report = {
        "recovered_case_ids": [],
        "failed_cases": [],
    }

    if not directory.exists():
        return report

    if not directory.is_dir():
        raise ValueError("Support-case path must be a directory.")

    for file_path in sorted(directory.glob("SA-*.json")):
        case_id = file_path.stem

        if not re.fullmatch(r"SA-[A-F0-9]{8}", case_id):
            continue

        try:
            summary = load_support_case(case_id, directory)

            # Ignore legacy and already-linked support cases.
            if summary.get("linkage_status") != "pending":
                continue

            recover_pending_support_case(
                case_id,
                directory,
                conversation_dir
            )

            report["recovered_case_ids"].append(case_id)

        except Exception as error:
            report["failed_cases"].append({
                "case_id": case_id,
                "error": str(error),
                "error_type": type(error).__name__,
            })

            # One failed record must not stop other recoveries.
            continue

    return report

def mark_support_case_linked(case_id, case_path=None):
    """Atomically mark a persisted support case as linked."""

    if not isinstance(case_id, str) or not re.fullmatch(
        r"SA-[A-F0-9]{8}", case_id
    ):
        raise ValueError("Invalid support case ID.")

    if case_path is None:
        case_path = (
            Path(__file__).resolve().parent
            / "support_cases"
            / f"{case_id}.json"
        )
    else:
        case_path = Path(case_path)

    if case_path.name != f"{case_id}.json":
        raise ValueError("Support case path does not match its ID.")

    if not case_path.is_file():
        raise FileNotFoundError(
            f"Support case not found: {case_id}"
        )

    with case_path.open("r", encoding="utf-8") as file:
        summary = json.load(file)

    if not isinstance(summary, dict):
        raise ValueError("Invalid support case structure.")

    if summary.get("case_id") != case_id:
        raise ValueError("Support case ID mismatch.")

    conversation_id = summary.get("conversation_id")

    if not isinstance(conversation_id, str) or not re.fullmatch(
        r"CONV-[A-F0-9]{12}", conversation_id
    ):
        raise ValueError("Invalid support case conversation ID.")

    current_status = summary.get("linkage_status")

    # Repeated confirmation must not modify an already linked case.
    if current_status == "linked":
        return case_path

    if current_status != "pending":
        raise ValueError("Support case is not awaiting linkage.")

    summary["linkage_status"] = "linked"

    summary["linkage_updated_at_utc"] = datetime.now(
        timezone.utc
    ).isoformat(timespec="seconds")

    temporary_path = Path(str(case_path) + ".tmp")

    try:
        with temporary_path.open("w", encoding="utf-8") as file:
            json.dump(
                summary,
                file,
                indent=4,
                ensure_ascii=False
            )
            file.write("\n")

        temporary_path.replace(case_path)

    finally:
        if temporary_path.exists():
            temporary_path.unlink()

    return case_path

def recover_pending_support_case(
    case_id,
    support_case_dir=None,
    conversation_dir=None
):
    """Recover a pending support case and safely link its conversation."""

    support_case = load_support_case(
        case_id,
        support_case_dir
    )

    conversation_id = support_case.get("conversation_id")

    if not conversation_id:
        raise ValueError(
            "Support case has no originating conversation."
        )

    linkage_status = support_case.get("linkage_status")

    if linkage_status not in {"pending", "linked"}:
        raise ValueError("Invalid support-case linkage status.")

    if not isinstance(
        support_case.get("support_follow_up_required"),
        bool
    ):
        raise ValueError(
            "Invalid support-case follow-up status."
        )

    final_status = (
        "handed_off"
        if support_case["support_follow_up_required"]
        else "completed"
    )

    conversation = load_conversation(
        conversation_id,
        conversation_dir
    )

    if conversation.get("case_id") not in (None, case_id):
        raise ValueError(
            "Conversation is already linked to another support case."
        )

    # An already linked case must match its saved conversation.
    if linkage_status == "linked":
        if (
            conversation.get("case_id") != case_id
            or conversation.get("status") != final_status
        ):
            raise ValueError(
                "Linked support case and conversation are inconsistent."
            )

        return support_case

    previous_state = deepcopy(conversation)

    try:
        for question, answer in support_case[
            "diagnostic_answers"
        ].items():

            normalized_question = validate_information_keys(
                [question]
            )[0]

            safe_answer = sanitize_support_answer(
                question,
                answer
            ).strip()

            existing_answer = conversation[
                "known_facts"
            ].get(normalized_question)

            if existing_answer is not None:
                if existing_answer.strip() != safe_answer:
                    raise ValueError(
                        "Support-case answer conflicts with "
                        f"saved conversation: {normalized_question}"
                    )

                # Existing answers must not create duplicate events.
                continue

            record_answer(
                conversation,
                question,
                answer,
                "customer",
                sanitize_support_answer
            )

        conversation["case_id"] = case_id

        current_status = conversation["status"]

        if current_status != final_status:
            transition_conversation_status(
                conversation,
                final_status
            )

        save_conversation(
            conversation,
            sanitize_support_answer,
            conversation_dir
        )

    except Exception:
        conversation.clear()
        conversation.update(previous_state)
        raise

    case_path = (
        Path(support_case_dir)
        if support_case_dir is not None
        else Path(__file__).resolve().parent / "support_cases"
    ) / f"{case_id}.json"

    # Confirm linkage only after the conversation is safely persisted.
    mark_support_case_linked(
        case_id,
        case_path
    )

    return load_support_case(
        case_id,
        support_case_dir
    )

def run_support_handoff(
    issue_type,
    diagnostic_answers,
    recommendation,
    mandatory_escalation=False,
    conversation=None
):
    """Ask for the troubleshooting outcome and generate a support summary."""

    print("\n--- RESOLUTION CONFIRMATION ---")

    action_attempted = input(
        "What troubleshooting action was attempted? "
        "(Describe it, or type None): "
    ).strip()

    if not action_attempted or action_attempted.lower() == "none":
        action_attempted = "No action attempted or recorded"

    print("\nDid the troubleshooting resolve the issue?")
    print("1. Yes, resolved")
    print("2. No, still unresolved")
    print("3. Not sure")

    resolution_choice = input("Enter choice (1-3): ").strip()

    resolution_options = {
        "1": "resolved",
        "2": "unresolved",
        "3": "unsure"
    }

    resolution_status = resolution_options.get(resolution_choice)

    if resolution_status is None:
        print("Invalid selection. Support summary was not generated.")
        return None

    summary = build_support_summary(
        issue_type,
        diagnostic_answers,
        recommendation,
        action_attempted,
        resolution_status,
        mandatory_escalation=mandatory_escalation
    )

    # Track the originating conversation for recoverable handoff.
    if conversation is not None:
        summary["conversation_id"] = conversation["conversation_id"]
        summary["linkage_status"] = "pending"

    try:
        saved_path = save_support_case(summary)
        print("\nSupport case saved successfully:")
        print(saved_path)

        if conversation is not None:
            final_status = (
                "handed_off"
                if summary["support_follow_up_required"]
                else "completed"
            )

            try:
                persist_conversation_with_support_case(
                    conversation,
                    diagnostic_answers,
                    summary["case_id"],
                    final_status
                )

            except Exception as error:
                print("\nWarning: Support case was saved,")
                print("but conversation state could not be saved.")
                print("Error:", error)

            else:
                print("\nConversation saved successfully:")
                print(conversation["conversation_id"])

                try:
                    mark_support_case_linked(
                        summary["case_id"],
                        saved_path
                    )

                except Exception as error:
                    print(
                        "\nWarning: Conversation was saved, "
                        "but support-case linkage could not be confirmed."
                    )
                    print("The support case remains pending for recovery.")
                    print("Error:", error)

                else:
                    print("\nSupport-case linkage confirmed.")

    except OSError as error:
        print("\nWarning: Support summary was generated,")
        print("but the JSON file could not be saved.")
        print("Error:", error)

    print("\n========== SUPPORT CASE SUMMARY ==========")
    print("Case ID:", summary["case_id"])
    print("Created (UTC):", summary["created_at_utc"])
    print("Issue:", summary["issue_type"])

    print("\nDiagnostic answers:")
    for question, answer in summary["diagnostic_answers"].items():
        print(f"- {question}: {answer}")

    print("\nRecommended action:", summary["recommended_next_action"])
    print("Action attempted:", summary["action_attempted"])
    print("Resolution:", summary["resolution_status"])
    print("Case status:", summary["case_status"])
    print("Human support follow-up:", summary["support_follow_up_required"])
    print("==========================================")

    return summary

def detect_critical_safety_issue(customer_message):
    """
    Detect potentially dangerous electrical complaints.

    Handles common hazard descriptions, negation,
    documentation references and historical reports.
    """

    message = str(customer_message or "").strip().lower()

    if not message:
        return False

    # Remove known non-hazard software/testing expressions.
    message = re.sub(
        r"\bsmoke\s+test\b",
        " ",
        message
    )

    message = re.sub(
        r"\bfire\s+safety\b",
        " ",
        message
    )

    clauses = re.split(
        r"[.!?;,\n]+|\b(?:but|however|although|yet)\b",
        message
    )

    hazard_patterns = [
        r"\b(?:burning smell|smell of burning|"
        r"smells?\s+(?:like\s+)?(?:burnt|burned|burning)|"
        r"(?:burnt|burned) smell)\b",

        r"\bsmok(?:e|es|ed|ing)\b",

        r"\bspark(?:s|ed|ing)?\b",

        r"\b(?:electrical|electric) shock\b",

        r"\boverheat(?:ing|ed)?\b",

        r"\b(?:melting|melted)\b",

        r"\bflames?\b",

        r"\bfire\b",

        r"\b(?:very|extremely|unusually|dangerously|"
        r"excessively)\s+hot\s+to\s+(?:the\s+)?touch\b",

        r"\bhot\s+to\s+(?:the\s+)?touch\b",
    ]

    negation_before = re.compile(
        r"\b(?:no|not|never|without|isn't|aren't|"
        r"wasn't|weren't|doesn't|don't|didn't|"
        r"hasn't|haven't|hadn't)\b"
        r"(?:[\s-]+\w+){0,4}\s*$",
        re.IGNORECASE
    )

    negation_after = re.compile(
        r"^\s*(?:(?:is|are|was|were|has|have|had|"
        r"does|do|did)\s+not\b|"
        r"(?:isn't|aren't|wasn't|weren't|hasn't|"
        r"haven't|hadn't|doesn't|don't|didn't)\b|"
        r"no\s+longer\b|absent\b)",
        re.IGNORECASE
    )

    for clause in clauses:

        # Ignore explicit references to hazard terminology
        # in manuals, documentation and support articles.
        documentation_reference = (
            re.search(
                r"\b(?:manual|support\s+article|article|"
                r"documentation|guide)\b.*"
                r"\b(?:mentions?|mentioned|says?|said|"
                r"states?|stated|lists?|listed|"
                r"describes?|described|refers?\s+to|"
                r"appears?|appeared)\b",
                clause,
                re.IGNORECASE
            )
        )

        if documentation_reference:
            continue

        for pattern in hazard_patterns:

            for match in re.finditer(
                pattern,
                clause,
                re.IGNORECASE
            ):

                preceding_text = clause[:match.start()]
                following_text = clause[match.end():]

                if negation_before.search(preceding_text):
                    continue

                if negation_after.search(following_text):
                    continue

                return True

    return False

def build_critical_safety_support_summary(customer_message):
    """Build the mandatory support summary for an electrical safety concern."""

    recommendation = (
        "CRITICAL ELECTRICAL SAFETY CONCERN.\n"
        "Stop using the affected lighting product.\n"
        "Do not touch, open or attempt to repair the product.\n"
        "Keep people away from the affected equipment.\n"
        "If there is smoke, fire or immediate danger, move away "
        "and contact local emergency services.\n"
        "Otherwise, seek assistance from qualified electrical "
        "support or the manufacturer."
    )

    return build_support_summary(
        "Critical electrical safety concern",
        {"customer_report": customer_message},
        recommendation,
        "No further troubleshooting performed",
        "unresolved",
        mandatory_escalation=True
    )

def run_critical_safety_handoff(customer_message):
    """Create a mandatory safety escalation without further troubleshooting."""

    recommendation = (
        "CRITICAL ELECTRICAL SAFETY CONCERN.\n"
        "Stop using the affected lighting product.\n"
        "Do not touch, open or attempt to repair the product.\n"
        "Keep people away from the affected equipment.\n"
        "If there is smoke, fire or immediate danger, move away "
        "and contact local emergency services.\n"
        "Otherwise, seek assistance from qualified electrical "
        "support or the manufacturer."
    )

    summary = build_critical_safety_support_summary(
        customer_message
    )

    try:
        saved_path = save_support_case(summary)

        print("\nSafety support case saved:")
        print(saved_path)

    except OSError as error:
        print("\nWARNING: Safety summary generated but could not be saved.")
        print("Error:", error)

    print("\n========== CRITICAL SAFETY HANDOFF ==========")
    print("Case ID:", summary["case_id"])
    print("Case status:", summary["case_status"])
    print("Mandatory escalation:", summary["mandatory_escalation"])
    print("Human support follow-up:", summary["support_follow_up_required"])
    print("Recommended action:", summary["recommended_next_action"])
    print("=============================================")

    return summary

def resume_existing_conversation():
    """Load an active conversation and resume its diagnostic workflow."""

    print("\n--- RESUME EXISTING CONVERSATION ---")

    conversation_id = input(
        "Enter your conversation ID: "
    ).strip()

    if not conversation_id:
        print("Conversation ID cannot be empty.")
        return

    try:
        conversation = load_conversation(conversation_id)

    except FileNotFoundError:
        print("\nNo saved conversation was found with that ID.")
        return

    except (ConversationStateError, json.JSONDecodeError, OSError) as error:
        print("\nUnable to load the saved conversation.")
        print("Error:", error)
        return

    if conversation["status"] != "active":
        print(
            "\nThis conversation cannot be resumed."
        )
        print("Current status:", conversation["status"])
        return

    print("\nConversation loaded successfully.")
    print("Conversation ID:", conversation["conversation_id"])
    print("Original intent:", conversation["intent"])

    intent = conversation["intent"]

    try:
        if intent == "app_control":
            run_app_control_diagnostic(conversation)

        elif intent == "cloud_remote_control":
            run_remote_control_diagnostic(conversation)

        elif intent == "alexa_voice_control":
            run_voice_diagnostic("alexa", conversation)

        elif intent == "google_home_voice_control":
            run_voice_diagnostic("google home", conversation)

        elif intent == "pairing_setup":
            run_pairing_diagnostic(conversation)

        else:
            print(
                "\nThis conversation does not have a supported "
                "diagnostic workflow for resumption."
            )

    except ConversationPersistenceError as error:
        print("\nWARNING: Diagnostic paused.")
        print("Customer answer could not be saved.")
        print("Error:", error)
        print("The last successfully saved conversation is preserved.")

def main():
    print("=" * 55)
    print("                 SMARTASSIST AI")
    print("       Smart Lighting Diagnostic Assistant")
    print("=" * 55)

    print("\nFIRST: What would you like to do?")
    print("1. Describe my problem in normal language (AI assistance)")
    print("2. Select an issue from the traditional menu")
    print("3. Resume an existing conversation")

    reporting_choice = input("\nChoose option 1, 2 or 3: ").strip()

    if reporting_choice == "1":
        customer_message = input("\nDescribe your problem: ").strip()

        # Safety check must happen before AI classification.
        if detect_critical_safety_issue(customer_message):
            print("\nCRITICAL SAFETY ISSUE DETECTED.")
            print("Normal troubleshooting has been stopped.")

            run_critical_safety_handoff(customer_message)
            return

        try:
            classification = classify_customer_message_gemini(customer_message)

            # Allow one clarification attempt.
            clarification_attempted = False

            while (
                classification["needs_clarification"]
                and not clarification_attempted
            ):
                print("\nCLARIFICATION NEEDED")
                print(
                    "SmartAssist:",
                    classification["clarifying_question"]
                )

                clarification_answer = input(
                    "\nPlease clarify your issue: "
                ).strip()

                if not clarification_answer:
                    break

                clarified_message = (
                    f"Original customer message: {customer_message}\n"
                    f"Customer clarification: {clarification_answer}"
                )

                # Recheck safety before sending clarification to Gemini.
                if detect_critical_safety_issue(clarification_answer):
                    print("\nCRITICAL SAFETY ISSUE DETECTED.")
                    print("Normal troubleshooting has been stopped.")

                    run_critical_safety_handoff(clarified_message)
                    return

                clarification_attempted = True

                classification = classify_customer_message_gemini(
                    clarified_message
                )

            print("\nAI CLASSIFICATION")
            print("Intent:", classification["intent"])
            print("Confidence:", classification["confidence"])

            if classification["needs_clarification"]:
                print(
                    "\nSmartAssist could not confidently identify "
                    "the issue."
                )
                print("Please select the issue manually.")
                issue_choice = None

            else:
                intent_to_choice = {
                    "app_control": "1",
                    "cloud_remote_control": "2",
                    "alexa_voice_control": "3",
                    "google_home_voice_control": "4",
                    "pairing_setup": "5",
                }

                issue_choice = intent_to_choice.get(
                    classification["intent"]
                )

                if issue_choice is None:
                    print(
                        "AI could not safely select a diagnostic flow."
                    )

        except IntentClassificationError as error:
            print("\nAI classification unavailable:", error)
            print("Please use the traditional menu instead.")
            issue_choice = None

    elif reporting_choice == "2":
        issue_choice = None

    elif reporting_choice == "3":
        resume_existing_conversation()
        return

    else:
        print("\nInvalid reporting option. Please run the program again.")
        return
     # Show the traditional menu whenever AI cannot select an issue
    # or when the customer chooses manual selection.
    if issue_choice is None:
        print("\nTRADITIONAL ISSUE MENU")

        for number, issue in ISSUE_TYPES.items():
            print(f"{number}. {issue}")

        issue_choice = input("\nSelect an option (1-6): ").strip()
    selected_issue = ISSUE_TYPES.get(issue_choice)

    if selected_issue is None:
        print("\nInvalid selection. Please run the program again.")
        return

    intent_by_choice = {
    "1": "app_control",
    "2": "cloud_remote_control",
    "3": "alexa_voice_control",
    "4": "google_home_voice_control",
    "5": "pairing_setup",
    }

    conversation = None

    if issue_choice in intent_by_choice:
        selected_intent = intent_by_choice[issue_choice]

        conversation = create_conversation(
        intent=selected_intent,
        matched_channels=[selected_intent]
        )

        print("\nConversation started:", conversation["conversation_id"])

    print("\nSelected issue:", selected_issue)

    try:
        # Option 1: Disabled device card / app control
        if issue_choice == "1":
            run_app_control_diagnostic(conversation)

        # Option 2: Cloud remote control
        elif issue_choice == "2":
            run_remote_control_diagnostic(conversation)

        # Option 3: Alexa
        elif issue_choice == "3":
            run_voice_diagnostic("alexa", conversation)

        # Option 4: Google Home
        elif issue_choice == "4":
            run_voice_diagnostic("google home", conversation)

        # Option 5: Device pairing
        elif issue_choice == "5":
            run_pairing_diagnostic(conversation)

        # Option 6: Unclear or multiple issues
        elif issue_choice == "6":
            print("\nCLARIFICATION REQUIRED")
            print("Ask which control method is failing:")
            print("App, away-from-home control, Alexa, Google Home or pairing.")
            print("Record multiple affected channels separately.")

    except ConversationPersistenceError as error:
        print("\nWARNING: Diagnostic paused.")
        print("Customer answer could not be saved.")
        print("Error:", error)
        print("The last successfully saved conversation is preserved.")


if __name__ == "__main__":
    main()

