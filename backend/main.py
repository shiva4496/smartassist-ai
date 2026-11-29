
# SmartAssist AI
# Control-channel identification and first diagnostic workflow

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



def run_voice_diagnostic(assistant):
    """Ask diagnostic questions for Alexa or Google Home."""

    print("\n--- VOICE CONTROL DIAGNOSTICS ---")
    print(f"Selected assistant: {assistant.title()}")

    # Question 1: Does app control work?
    print("\nQ1. Does the device work in the Sternet Smart app?")
    print("1. Yes")
    print("2. No")
    print("3. Not sure")

    app_choice = input("Enter choice (1-3): ").strip()

    if app_choice not in ("1", "2", "3"):
        print("Invalid choice. Please restart the program.")
        return

    app_control = {
        "1": True,
        "2": False,
        "3": None
    }[app_choice]

    # Do not continue voice troubleshooting if app control
    # is also failing or its status is unclear.
    if app_control is not True:
        response = get_voice_control_action(
            app_control,
            "unknown",
            "Unknown / Not visible",
            assistant
        )
        print("\nRECOMMENDED NEXT ACTION")
        print("-" * 50)
        print(response)
        print("-" * 50)
        return

    # Question 2: Account eligibility
    print("\nQ2. What type of Sternet Smart account do you use?")
    print("1. Registered account")
    print("2. Guest login")
    print("3. Not sure")

    account_choice = input("Enter choice (1-3): ").strip()

    account_types = {
        "1": "registered",
        "2": "guest",
        "3": "unknown"
    }

    account_type = account_types.get(account_choice)

    if account_type is None:
        print("Invalid choice. Please restart the program.")
        return

    # Account eligibility must be established before
    # continuing with cloud and provider troubleshooting.
    if account_type != "registered":
        response = get_voice_control_action(
            True,
            account_type,
            "Unknown / Not visible",
            assistant
        )
        print("\nRECOMMENDED NEXT ACTION")
        print("-" * 50)
        print(response)
        print("-" * 50)
        return

    # Question 3: Capture exact customer-reported cloud status
    print("\nQ3. What cloud status does the Sternet Smart app show?")

    for number, status in CLOUD_STATUS_OPTIONS.items():
        print(f"{number}. {status}")

    cloud_choice = input("Enter choice (1-5): ").strip()

    cloud_status = CLOUD_STATUS_OPTIONS.get(cloud_choice)

    if cloud_status is None:
        print("Invalid choice. Please restart the program.")
        return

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


def run_app_control_diagnostic():
    """Guide a customer through disabled device-card diagnostics."""

    print("\n--- APP CONTROL DIAGNOSTICS ---")

    # Question 1: Number of affected devices
    print("\nQ1. How many devices are affected?")
    print("1. Only one device")
    print("2. Multiple devices")

    device_choice = input("Enter choice (1-2): ").strip()

    affected_devices = {
        "1": "one",
        "2": "multiple"
    }.get(device_choice)

    if affected_devices is None:
        print("Invalid choice. Please restart the program.")
        return

    # Question 2: 2.4 GHz home Wi-Fi
    print("\nQ2. Is your device connected to the 2.4 GHz home Wi-Fi?")
    print("1. Yes")
    print("2. No")
    print("3. Not sure")

    wifi_choice = input("Enter choice (1-3): ").strip()

    wifi_status = {
        "1": "yes",
        "2": "no",
        "3": "unknown"
    }.get(wifi_choice)

    if wifi_status is None:
        print("Invalid choice. Please restart the program.")
        return

    # Question 3: Exact cloud status reported by the customer
    print("\nQ3. What cloud status does the Sternet Smart app show?")

    for number, status in CLOUD_STATUS_OPTIONS.items():
        print(f"{number}. {status}")

    cloud_choice = input("Enter choice (1-5): ").strip()

    cloud_status = CLOUD_STATUS_OPTIONS.get(cloud_choice)

    if cloud_status is None:
        print("Invalid choice. Please restart the program.")
        return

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




def main():
    print("=" * 55)
    print("                 SMARTASSIST AI")
    print("       Smart Lighting Diagnostic Assistant")
    print("=" * 55)

    print("\nFIRST: What is not working?")

    for number, issue in ISSUE_TYPES.items():
        print(f"{number}. {issue}")

    issue_choice = input("\nSelect an option (1-6): ").strip()

    selected_issue = ISSUE_TYPES.get(issue_choice)

    if selected_issue is None:
        print("\nInvalid selection. Please run the program again.")
        return

    print("\nSelected issue:", selected_issue)

    # Option 1: Disabled device card / app control
    if issue_choice == "1":
        run_app_control_diagnostic()

    # Option 2: Cloud remote control
    elif issue_choice == "2":
        print("\nNEXT WORKFLOW: Cloud remote control")
        print("First check whether the device works inside the home.")
        print("Then check whether it fails when the customer is away.")
        print("Capture the exact in-app cloud status.")
        print("Detailed workflow will be added separately.")

    # Option 3: Alexa
    elif issue_choice == "3":
        run_voice_diagnostic("alexa")

    # Option 4: Google Home
    elif issue_choice == "4":
        run_voice_diagnostic("google home")

    # Option 5: Device pairing
    elif issue_choice == "5":
        print("\nNEXT WORKFLOW: Device pairing")
        print("Check the 2.4 GHz home Wi-Fi requirement.")
        print("Explain the temporary ST_Smart device hotspot.")
        print("Never ask the customer to share their Wi-Fi password.")
        print("Detailed workflow will be added separately.")

    # Option 6: Unclear or multiple issues
    elif issue_choice == "6":
        print("\nCLARIFICATION REQUIRED")
        print("Ask which control method is failing:")
        print("App, away-from-home control, Alexa, Google Home or pairing.")
        print("Record multiple affected channels separately.")


if __name__ == "__main__":
    main()

