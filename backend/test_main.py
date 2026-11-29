
import unittest

from main import (
    get_next_action,
    get_voice_control_action,
    get_app_control_action
)


class TestSmartAssistDiagnostics(unittest.TestCase):

    def test_connected_status(self):
        response = get_next_action("Connected / Online")

        self.assertIn(
            "other devices in the same account",
            response.lower()
        )

    def test_disconnected_status(self):
        response = get_next_action(
            "Disconnected / Offline (Cloud Unreachable)"
        )

        self.assertIn("2.4 ghz home wi-fi", response.lower())
        self.assertIn("do not reset the device yet", response.lower())

    def test_local_lan_status(self):
        response = get_next_action("Local / LAN Only")

        self.assertIn("same home wi-fi", response.lower())
        self.assertIn("away from home", response.lower())

    def test_reconnecting_status(self):
        response = get_next_action("Reconnecting / Queued")

        self.assertIn("wait briefly", response.lower())
        self.assertIn("do not immediately reset", response.lower())

    def test_unknown_status(self):
        response = get_next_action("Unknown / Not visible")

        self.assertIn("exact status", response.lower())
        self.assertIn("escalate to human support", response.lower())






    def test_voice_app_control_also_fails(self):
        response = get_voice_control_action(
            False, "registered",
            "Connected / Online", "alexa"
        )
        self.assertIn("app/device-control issue first", response.lower())

    def test_guest_account_not_eligible(self):
        response = get_voice_control_action(
            True, "guest",
            "Connected / Online", "alexa"
        )
        self.assertIn("registered Sternet Smart account", response)

    def test_voice_disconnected_cloud(self):
        response = get_voice_control_action(
            True, "registered",
            "Disconnected / Offline (Cloud Unreachable)", "alexa"
        )
        self.assertIn("2.4 GHz home Wi-Fi", response)

    def test_voice_reconnecting_cloud(self):
        response = get_voice_control_action(
            True, "registered",
            "Reconnecting / Queued", "alexa"
        )
        self.assertIn("wait briefly", response.lower())

    def test_alexa_specific_recovery(self):
        response = get_voice_control_action(
            True, "registered",
            "Connected / Online", "alexa"
        )
        self.assertIn("rediscover it", response.lower())
        self.assertIn("alexa app", response.lower())

    def test_google_home_separate_recovery(self):
        response = get_voice_control_action(
            True, "registered",
            "Connected / Online", "google home"
        )
        self.assertIn("not yet been validated", response.lower())
        self.assertIn("do not copy alexa", response.lower())

    def test_voice_unknown_cloud_status(self):
        response = get_voice_control_action(
            True, "registered",
            "Unknown / Not visible", "alexa"
        )
        self.assertIn("exact status", response.lower())
        self.assertIn("escalate", response.lower())



    def test_app_single_device_online(self):
        response = get_app_control_action(
            "one", "yes", "Connected / Online"
        )
        self.assertIn("remove-and-re-add", response.lower())

    def test_app_multiple_devices_online(self):
        response = get_app_control_action(
            "multiple", "yes", "Connected / Online"
        )
        self.assertIn("multiple devices", response.lower())
        self.assertIn("do not remove or reset all", response.lower())

    def test_app_offline_wifi_unavailable(self):
        response = get_app_control_action(
            "one", "no",
            "Disconnected / Offline (Cloud Unreachable)"
        )
        self.assertIn("2.4 GHz home Wi-Fi", response)

    def test_app_offline_wifi_unknown(self):
        response = get_app_control_action(
            "one", "unknown",
            "Disconnected / Offline (Cloud Unreachable)"
        )
        self.assertIn("2.4 GHz home Wi-Fi", response)

    def test_app_reconnecting(self):
        response = get_app_control_action(
            "one", "yes", "Reconnecting / Queued"
        )
        self.assertIn("do not immediately reset", response.lower())

    def test_app_local_lan(self):
        response = get_app_control_action(
            "one", "yes", "Local / LAN Only"
        )
        self.assertIn("same home wi-fi", response.lower())

    def test_app_unknown_status(self):
        response = get_app_control_action(
            "one", "yes", "Unknown / Not visible"
        )
        self.assertIn("exact status", response.lower())
        self.assertIn("escalate", response.lower())

    def test_app_online_wifi_unconfirmed(self):
        response = get_app_control_action(
            "one", "unknown", "Connected / Online"
        )
        self.assertIn("2.4 GHz home Wi-Fi", response)




if __name__ == "__main__":
    unittest.main()
