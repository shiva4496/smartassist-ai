import unittest

from api_diagnostics import (
    get_next_question_key,
    get_question_definition,
    get_diagnostic_result,
)


class TestAPIDiagnostics(unittest.TestCase):

    def test_app_control_question_sequence(self):
        facts = {}

        expected = [
            "affected_devices",
            "2.4GHz_home_wifi",
            "customer_reported_cloud_status",
        ]

        for key in expected:
            actual = get_next_question_key("app_control", facts)
            self.assertEqual(actual, key)
            facts[key] = (
                "one" if key == "affected_devices"
                else "yes" if key == "2.4GHz_home_wifi"
                else "Connected / Online"
            )

        self.assertIsNone(
            get_next_question_key("app_control", facts)
        )

    def test_voice_branch_stops_when_app_control_fails(self):
        facts = {"app_control_works": "No"}

        self.assertIsNone(
            get_next_question_key("alexa_voice_control", facts)
        )

    def test_voice_branch_asks_account_after_app_works(self):
        facts = {"app_control_works": "Yes"}

        self.assertEqual(
            get_next_question_key("alexa_voice_control", facts),
            "account_type"
        )

    def test_voice_guest_account_stops_cloud_questions(self):
        facts = {
            "app_control_works": "Yes",
            "account_type": "guest",
        }

        self.assertIsNone(
            get_next_question_key("google_home_voice_control", facts)
        )

    def test_voice_registered_account_asks_cloud_status(self):
        facts = {
            "app_control_works": "Yes",
            "account_type": "registered",
        }

        self.assertEqual(
            get_next_question_key("alexa_voice_control", facts),
            "cloud_status"
        )

    def test_remote_control_stops_when_home_control_fails(self):
        facts = {"in_home_control": "no"}

        self.assertIsNone(
            get_next_question_key("cloud_remote_control", facts)
        )

    def test_remote_control_asks_away_status(self):
        facts = {"in_home_control": "yes"}

        self.assertEqual(
            get_next_question_key("cloud_remote_control", facts),
            "away_from_home_control"
        )

    def test_remote_control_asks_cloud_after_away_fails(self):
        facts = {
            "in_home_control": "yes",
            "away_from_home_control": "no",
        }

        self.assertEqual(
            get_next_question_key("cloud_remote_control", facts),
            "cloud_status"
        )

    def test_pairing_stops_without_24ghz_wifi(self):
        facts = {"2.4 GHz home Wi-Fi available": "no"}

        self.assertIsNone(
            get_next_question_key("pairing_setup", facts)
        )

    def test_pairing_asks_wifi_security(self):
        facts = {"2.4 GHz home Wi-Fi available": "yes"}

        self.assertEqual(
            get_next_question_key("pairing_setup", facts),
            "Home Wi-Fi WPA/WPA2 security"
        )

    def test_pairing_stops_without_wpa_wpa2(self):
        facts = {
            "2.4 GHz home Wi-Fi available": "yes",
            "Home Wi-Fi WPA/WPA2 security": "no",
        }

        self.assertIsNone(
            get_next_question_key("pairing_setup", facts)
        )

    def test_pairing_asks_hotspot_visibility(self):
        facts = {
            "2.4 GHz home Wi-Fi available": "yes",
            "Home Wi-Fi WPA/WPA2 security": "yes",
        }

        self.assertEqual(
            get_next_question_key("pairing_setup", facts),
            "ST_Smart hotspot visible"
        )

    def test_pairing_asks_phone_connection(self):
        facts = {
            "2.4 GHz home Wi-Fi available": "yes",
            "Home Wi-Fi WPA/WPA2 security": "yes",
            "ST_Smart hotspot visible": "yes",
        }

        self.assertEqual(
            get_next_question_key("pairing_setup", facts),
            "Phone connected to ST_Smart"
        )

    def test_invalid_stored_answer_is_rejected(self):
        facts = {"affected_devices": "many"}

        with self.assertRaises(ValueError):
            get_next_question_key("app_control", facts)

    def test_unsupported_intent_is_rejected(self):
        with self.assertRaises(ValueError):
            get_next_question_key("hardware_repair", {})

    def test_question_definition_preserves_exact_key(self):
        result = get_question_definition(
            "Phone connected to ST_Smart"
        )

        self.assertEqual(
            result["question_key"],
            "Phone connected to ST_Smart"
        )

        self.assertTrue(result["question"])
        self.assertEqual(len(result["options"]), 3)

    def test_app_control_generates_existing_diagnostic_recommendation(self):
        facts = {
            "affected_devices": "one",
            "2.4GHz_home_wifi": "yes",
            "customer_reported_cloud_status": "Connected / Online",
        }

        result = get_diagnostic_result("app_control", facts)

        self.assertEqual(
            result["issue_type"],
            "Sternet Smart app control / disabled device card",
        )
        self.assertEqual(result["diagnostic_answers"], facts)
        self.assertIn("Connected / Online", result["recommendation"])

    def test_incomplete_diagnostic_is_rejected(self):
        facts = {
            "affected_devices": "one",
            "2.4GHz_home_wifi": "yes",
        }

        with self.assertRaises(ValueError):
            get_diagnostic_result("app_control", facts)

    def test_voice_diagnostic_stops_when_app_control_fails(self):
        facts = {
            "app_control_works": "No",
        }

        result = get_diagnostic_result(
            "alexa_voice_control",
            facts,
        )

        self.assertEqual(result["issue_type"], "Alexa voice control")
        self.assertIn("Diagnose the Sternet Smart app", result["recommendation"])

    def test_remote_diagnostic_handles_in_home_failure(self):
        facts = {
            "in_home_control": "no",
        }

        result = get_diagnostic_result(
            "cloud_remote_control",
            facts,
        )

        self.assertIn("Cloud remote control", result["issue_type"])
        self.assertIn("fails when the customer is at home", result["recommendation"])

    def test_pairing_diagnostic_handles_missing_24ghz_wifi(self):
        facts = {
            "2.4 GHz home Wi-Fi available": "no",
        }

        result = get_diagnostic_result("pairing_setup", facts)

        self.assertIn("pairing", result["issue_type"].lower())
        self.assertIn("2.4 GHz", result["recommendation"])


if __name__ == "__main__":
    unittest.main()