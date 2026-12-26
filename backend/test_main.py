from datetime import datetime, timezone
import unittest
import json
from tempfile import TemporaryDirectory
from conversation_state import create_conversation
from copy import deepcopy

from main import (
    get_next_action,
    get_voice_control_action,
    get_app_control_action,
    get_remote_control_action,
    get_pairing_action,
    build_support_summary,
    run_support_handoff,
    run_app_control_diagnostic,
    run_voice_diagnostic,
    run_remote_control_diagnostic,
    run_pairing_diagnostic,
    save_support_case
)

from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO
import main as smartassist_main

def make_main_classification(
    intent,
    needs_clarification=False,
    question=""
):
    return {
        "intent": intent,
        "confidence": "high",
        "needs_clarification": needs_clarification,
        "clarifying_question": question
    }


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


    def test_remote_home_control_fails(self):
        response = get_remote_control_action(
            "no", "no", "Disconnected / Offline (Cloud Unreachable)"
        )
        self.assertIn("app/device-control path first", response.lower())

    def test_remote_home_status_unknown(self):
        response = get_remote_control_action(
            "unknown", "no", "Unknown / Not visible"
        )
        self.assertIn("same home wi-fi", response.lower())

    def test_remote_away_control_works(self):
        response = get_remote_control_action(
            "yes", "yes", "Connected / Online"
        )
        self.assertIn("currently works", response.lower())
        self.assertIn("do not recommend a reset", response.lower())

    def test_remote_away_status_unknown(self):
        response = get_remote_control_action(
            "yes", "unknown", "Unknown / Not visible"
        )
        self.assertIn("not connected to the home wi-fi", response.lower())

    def test_remote_cloud_disconnected(self):
        response = get_remote_control_action(
            "yes", "no",
            "Disconnected / Offline (Cloud Unreachable)"
        )
        self.assertIn("2.4 ghz home wi-fi", response.lower())
        self.assertIn("do not reset", response.lower())

    def test_remote_local_lan_only(self):
        response = get_remote_control_action(
            "yes", "no", "Local / LAN Only"
        )
        self.assertIn("cloud connectivity is not confirmed", response.lower())

    def test_remote_reconnecting(self):
        response = get_remote_control_action(
            "yes", "no", "Reconnecting / Queued"
        )
        self.assertIn("wait briefly", response.lower())

    def test_remote_connected_but_failing(self):
        response = get_remote_control_action(
            "yes", "no", "Connected / Online"
        )
        self.assertIn("away-from-home control still fails", response.lower())
        self.assertIn("escalate", response.lower())

    def test_remote_unknown_cloud_status(self):
        response = get_remote_control_action(
            "yes", "no", "Unknown / Not visible"
        )
        self.assertIn("exact status", response.lower())
        self.assertIn("escalate", response.lower())

    def test_remote_invalid_home_input(self):
        response = get_remote_control_action(
            "maybe", "no", "Connected / Online"
        )
        self.assertIn("clarify", response.lower())


    def test_pairing_requires_24ghz(self):
        response = get_pairing_action(
            "no", "yes", "yes", "yes"
        )
        self.assertIn("2.4 GHz", response)

    def test_pairing_unknown_wifi_band(self):
        response = get_pairing_action(
            "unknown", "yes", "yes", "yes"
        )
        self.assertIn("confirm", response.lower())

    def test_pairing_open_wifi_not_supported(self):
        response = get_pairing_action(
            "yes", "no", "yes", "yes"
        )
        self.assertIn("open networks are not supported", response.lower())

    def test_pairing_hotspot_not_visible(self):
        response = get_pairing_action(
            "yes", "yes", "no", "no"
        )
        self.assertIn("blinking/pairing state", response.lower())
        self.assertIn("exact product model", response.lower())

    def test_pairing_phone_not_connected(self):
        response = get_pairing_action(
            "yes", "yes", "yes", "no"
        )
        self.assertIn("temporarily to st_smart", response.lower())

    def test_pairing_hotspot_connection_unknown(self):
        response = get_pairing_action(
            "yes", "yes", "yes", "unknown"
        )
        self.assertIn("connection to the device hotspot", response.lower())

    def test_pairing_ready_for_home_wifi(self):
        response = get_pairing_action(
            "yes", "yes", "yes", "yes"
        )
        self.assertIn("secured 2.4 ghz home wi-fi", response.lower())
        self.assertIn("never in smartassist chat", response.lower())


    def test_support_summary_resolved(self):
        summary = build_support_summary(
            "App control / disabled device card",
            {"cloud_status": "Connected / Online"},
            "Consider approved remove-and-re-add.",
            "Remove-and-re-add not yet attempted.",
            "resolved"
        )

        self.assertEqual(summary["case_status"], "Resolved")
        self.assertFalse(summary["support_follow_up_required"])

    def test_support_summary_unresolved(self):
        summary = build_support_summary(
            "Alexa voice control",
            {"account": "registered"},
            "Use approved Alexa recovery workflow.",
            "Rediscovery attempted; issue persists.",
            "unresolved"
        )

        self.assertEqual(
            summary["case_status"],
            "Needs human support review"
        )
        self.assertTrue(summary["support_follow_up_required"])

    def test_support_summary_unsure(self):
        summary = build_support_summary(
            "Cloud remote control",
            {"cloud_status": "Unknown / Not visible"},
            "Check the exact cloud status.",
            "No troubleshooting action attempted.",
            "unsure"
        )

        self.assertEqual(summary["resolution_status"], "unsure")
        self.assertTrue(summary["support_follow_up_required"])

    def test_support_summary_preserves_diagnostic_answers(self):
        summary = build_support_summary(
            "Device pairing",
            {
                "home_wifi": "2.4 GHz",
                "device_hotspot": "ST_Smart"
            },
            "Select secured home Wi-Fi in the app.",
            "Phone connected to temporary hotspot.",
            "unresolved"
        )

        self.assertEqual(
            summary["diagnostic_answers"]["device_hotspot"],
            "ST_Smart"
        )

    def test_support_summary_rejects_invalid_status(self):
        with self.assertRaises(ValueError):
            build_support_summary(
                "Alexa voice control",
                {},
                "Follow approved workflow.",
                "Not attempted",
                "maybe"
            )


    def test_interactive_handoff_resolved(self):
        with patch(
            "builtins.input",
            side_effect=["Device removed and re-added", "1"]
        ):
            output = StringIO()

            with redirect_stdout(output):
                summary = run_support_handoff(
                    "App control",
                    {"cloud_status": "Connected / Online"},
                    "Use approved remove-and-re-add workflow."
                )

        self.assertEqual(summary["resolution_status"], "resolved")
        self.assertFalse(summary["support_follow_up_required"])
        self.assertIn("SUPPORT CASE SUMMARY", output.getvalue())

    def test_interactive_handoff_unresolved(self):
        with patch(
            "builtins.input",
            side_effect=["Device rediscovered but issue persists", "2"]
        ):
            output = StringIO()

            with redirect_stdout(output):
                summary = run_support_handoff(
                    "Alexa voice control",
                    {"account": "registered"},
                    "Use approved Alexa recovery workflow."
                )

        self.assertEqual(summary["resolution_status"], "unresolved")
        self.assertTrue(summary["support_follow_up_required"])

    def test_interactive_handoff_unsure(self):
        with patch(
            "builtins.input",
            side_effect=["No action attempted", "3"]
        ):
            output = StringIO()

            with redirect_stdout(output):
                summary = run_support_handoff(
                    "Cloud remote control",
                    {"cloud_status": "Unknown / Not visible"},
                    "Check the exact cloud status."
                )

        self.assertEqual(summary["resolution_status"], "unsure")
        self.assertTrue(summary["support_follow_up_required"])

    def test_resolved_handoff_completes_conversation(self):
        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"]
        )

        with patch(
            "builtins.input",
            side_effect=["Device control restored", "1"]
        ), patch.object(
            smartassist_main,
            "save_support_case",
            return_value="test-case.json"
        ), patch.object(
            smartassist_main,
            "save_conversation"
        ) as save_conversation, redirect_stdout(StringIO()):

            summary = run_support_handoff(
                "App control",
                {"cloud_status": "Connected / Online"},
                "Approved recovery workflow.",
                conversation=conversation
            )

        self.assertEqual(summary["resolution_status"], "resolved")
        self.assertEqual(conversation["status"], "completed")
        self.assertEqual(conversation["case_id"], summary["case_id"])
        save_conversation.assert_called_once()

    def test_unresolved_handoff_marks_conversation_handed_off(self):
        conversation = create_conversation(
            intent="alexa_voice_control",
            matched_channels=["alexa_voice_control"]
        )

        with patch(
            "builtins.input",
            side_effect=["Alexa recovery attempted; issue persists", "2"]
        ), patch.object(
            smartassist_main,
            "save_support_case",
            return_value="test-case.json"
        ), patch.object(
            smartassist_main,
            "save_conversation"
        ) as save_conversation, redirect_stdout(StringIO()):

            summary = run_support_handoff(
                "Alexa voice control",
                {"account": "registered"},
                "Use approved Alexa recovery workflow.",
                conversation=conversation
            )

        self.assertTrue(summary["support_follow_up_required"])
        self.assertEqual(conversation["status"], "handed_off")
        self.assertEqual(conversation["case_id"], summary["case_id"])
        save_conversation.assert_called_once()

    def test_mandatory_escalation_hands_off_resolved_conversation(self):
        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"]
        )

        with patch(
            "builtins.input",
            side_effect=["Device control restored", "1"]
        ), patch.object(
            smartassist_main,
            "save_support_case",
            return_value="test-case.json"
        ), patch.object(
            smartassist_main,
            "save_conversation"
        ) as save_conversation, redirect_stdout(StringIO()):

            summary = run_support_handoff(
                "Electrical safety",
                {"customer_report": "Safety concern"},
                "Mandatory human review required.",
                mandatory_escalation=True,
                conversation=conversation
            )

        self.assertEqual(summary["resolution_status"], "resolved")
        self.assertTrue(summary["support_follow_up_required"])
        self.assertEqual(conversation["status"], "handed_off")
        self.assertEqual(conversation["case_id"], summary["case_id"])
        save_conversation.assert_called_once()

    def test_app_diagnostic_handoff_unresolved(self):
        with patch(
            "builtins.input",
            side_effect=[
                "1",
                "1",
                "1",
                "Device removed and re-added",
                "2"
            ]
        ):
            output = StringIO()

            with redirect_stdout(output):
                run_app_control_diagnostic()

        result = output.getvalue()

        self.assertIn("SUPPORT CASE SUMMARY", result)
        self.assertIn("Needs human support review", result)
        self.assertIn("Human support follow-up: True", result)

    def test_app_diagnostic_handoff_resolved(self):
        with patch(
            "builtins.input",
            side_effect=[
                "1",
                "1",
                "1",
                "Device control restored",
                "1"
            ]
        ):
            output = StringIO()

            with redirect_stdout(output):
                run_app_control_diagnostic()

        result = output.getvalue()

        self.assertIn("SUPPORT CASE SUMMARY", result)
        self.assertIn("Case status: Resolved", result)
        self.assertIn("Human support follow-up: False", result)

    def test_voice_diagnostic_saves_answers_live(self):
        conversation = create_conversation(
            intent="alexa_voice_control",
            matched_channels=["alexa_voice_control"]
        )

        saved_conversations = []

        def capture_save(conversation_data, sanitizer):
            saved_conversations.append(
                deepcopy(conversation_data)
            )

        with patch(
            "builtins.input",
            side_effect=["1", "1", "1", "None", "2"]
        ), patch.object(
            smartassist_main,
            "save_conversation",
            side_effect=capture_save
        ), patch.object(
            smartassist_main,
            "save_support_case",
            return_value="test-case.json"
        ), redirect_stdout(StringIO()):

            run_voice_diagnostic("alexa", conversation)

        self.assertGreaterEqual(len(saved_conversations), 7)

        # Question is saved before the customer answers.
        self.assertEqual(
            saved_conversations[0]["asked_questions"],
            ["app_control_works"]
        )
        self.assertEqual(
            saved_conversations[0]["known_facts"],
            {}
        )

        # Answer is saved immediately afterward.
        self.assertEqual(
            saved_conversations[1]["known_facts"]["app_control_works"],
            "Yes"
        )

        # Conditional account question is recorded.
        self.assertIn(
            "account_type",
            saved_conversations[2]["asked_questions"]
        )

        # Conditional cloud question is recorded.
        self.assertIn(
            "cloud_status",
            saved_conversations[4]["asked_questions"]
        )

        # Final support handoff links the case.
        self.assertIsNotNone(
            saved_conversations[-1]["case_id"]
        )

        self.assertEqual(
            len(saved_conversations[-1]["diagnostic_events"]),
            3
        )

    def test_app_control_diagnostic_saves_answers_live(self):
        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"]
        )

        saved_conversations = []

        def capture_save(conversation_data, sanitizer):
            saved_conversations.append(
                deepcopy(conversation_data)
            )

        with patch(
            "builtins.input",
            side_effect=["1", "1", "2", "None", "2"]
        ), patch.object(
            smartassist_main,
            "save_conversation",
            side_effect=capture_save
        ), patch.object(
            smartassist_main,
            "save_support_case",
            return_value="test-case.json"
        ), redirect_stdout(StringIO()):

            run_app_control_diagnostic(conversation)

        self.assertGreaterEqual(len(saved_conversations), 7)

        self.assertEqual(
            saved_conversations[0]["asked_questions"],
            ["affected_devices"]
        )
        self.assertEqual(
            saved_conversations[1]["known_facts"]["affected_devices"],
            "one"
        )

        self.assertIn(
            "2.4GHz_home_wifi",
            saved_conversations[2]["asked_questions"]
        )
        self.assertIn(
            "customer_reported_cloud_status",
            saved_conversations[4]["asked_questions"]
        )

        self.assertEqual(
            len(saved_conversations[-1]["diagnostic_events"]),
            3
        )
        self.assertIsNotNone(
            saved_conversations[-1]["case_id"]
        )

    def test_app_control_resumes_from_saved_answers(self):
        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"]
        )

        original_id = conversation["conversation_id"]

        # Simulate two previously answered diagnostic questions.
        for question, answer in [
            ("affected_devices", "one"),
            ("2.4GHz_home_wifi", "yes"),
        ]:
            smartassist_main.record_question_asked(
                conversation,
                question
            )

            smartassist_main.record_answer(
                conversation,
                question,
                answer,
                "customer",
                smartassist_main.sanitize_support_answer
            )

        saved_conversations = []

        def capture_save(conversation_data, sanitizer):
            saved_conversations.append(
                deepcopy(conversation_data)
            )

        with patch(
            "builtins.input",
            side_effect=["2", "None", "2"]
        ) as mocked_input, patch.object(
            smartassist_main,
            "save_conversation",
            side_effect=capture_save
        ), patch.object(
            smartassist_main,
            "save_support_case",
            return_value="test-case.json"
        ), redirect_stdout(StringIO()):

            run_app_control_diagnostic(conversation)

        # Only cloud status and support handoff inputs were requested.
        self.assertEqual(mocked_input.call_count, 3)

        self.assertIn(
            "Enter choice (1-5):",
            mocked_input.call_args_list[0].args[0]
        )

        # Original conversation identity is preserved.
        self.assertEqual(
            conversation["conversation_id"],
            original_id
        )

        # Previously saved answers remain unchanged.
        self.assertEqual(
            conversation["known_facts"]["affected_devices"],
            "one"
        )
        self.assertEqual(
            conversation["known_facts"]["2.4GHz_home_wifi"],
            "yes"
        )

        # Only one new diagnostic answer is added.
        self.assertEqual(
            len(conversation["diagnostic_events"]),
            3
        )

        self.assertEqual(
            conversation["known_facts"][
                "customer_reported_cloud_status"
            ],
            "Disconnected / Offline (Cloud Unreachable)"
        )

        # Final support handoff does not duplicate answers.
        self.assertEqual(
            len(saved_conversations[-1]["diagnostic_events"]),
            3
        )

        self.assertIsNotNone(
            saved_conversations[-1]["case_id"]
        )

    def test_app_control_resumes_when_all_answers_are_saved(self):
        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"]
        )

        original_id = conversation["conversation_id"]

        previous_answers = [
            ("affected_devices", "one"),
            ("2.4GHz_home_wifi", "yes"),
            ("customer_reported_cloud_status", "Connected / Online"),
        ]

        for question, answer in previous_answers:
            smartassist_main.record_question_asked(
                conversation,
                question
            )

            smartassist_main.record_answer(
                conversation,
                question,
                answer,
                "customer",
                smartassist_main.sanitize_support_answer
            )

        with patch(
            "builtins.input",
            side_effect=["Device control restored", "1"]
        ) as mocked_input, patch.object(
            smartassist_main,
            "save_conversation"
        ) as save_mock, patch.object(
            smartassist_main,
            "save_support_case",
            return_value="test-case.json"
        ), redirect_stdout(StringIO()) as output:

            run_app_control_diagnostic(conversation)

        # Only support-handoff inputs should be requested.
        self.assertEqual(mocked_input.call_count, 2)

        self.assertEqual(
            conversation["conversation_id"],
            original_id
        )

        # All three original answers remain unchanged.
        for question, answer in previous_answers:
            self.assertEqual(
                conversation["known_facts"][question],
                answer
            )

        # No duplicate diagnostic events.
        self.assertEqual(
            len(conversation["diagnostic_events"]),
            3
        )

        self.assertEqual(
            conversation["status"],
            "completed"
        )

        self.assertIsNotNone(conversation["case_id"])

        self.assertIn(
            "Q1. Previously recorded affected devices",
            output.getvalue()
        )

        self.assertIn(
            "Q2. Previously recorded 2.4 GHz Wi-Fi status",
            output.getvalue()
        )

        self.assertIn(
            "Q3. Previously recorded cloud status",
            output.getvalue()
        )

        save_mock.assert_called()

    def test_remote_control_resumes_from_saved_answers(self):
        conversation = create_conversation(
            intent="cloud_remote_control",
            matched_channels=["cloud_remote_control"]
        )

        original_id = conversation["conversation_id"]

        # Simulate two previously answered diagnostic questions.
        for question, answer in [
            ("in_home_control", "yes"),
            ("away_from_home_control", "no"),
        ]:
            smartassist_main.record_question_asked(
                conversation,
                question
            )

            smartassist_main.record_answer(
                conversation,
                question,
                answer,
                "customer",
                smartassist_main.sanitize_support_answer
            )

        saved_conversations = []

        def capture_save(conversation_data, sanitizer):
            saved_conversations.append(
                deepcopy(conversation_data)
            )

        with patch(
            "builtins.input",
            side_effect=["2", "None", "2"]
        ) as mocked_input, patch.object(
            smartassist_main,
            "save_conversation",
            side_effect=capture_save
        ), patch.object(
            smartassist_main,
            "save_support_case",
            return_value="test-case.json"
        ), redirect_stdout(StringIO()):

            run_remote_control_diagnostic(conversation)

        # Only cloud status and support-handoff inputs were requested.
        self.assertEqual(mocked_input.call_count, 3)

        self.assertIn(
            "Enter choice (1-5):",
            mocked_input.call_args_list[0].args[0]
        )

        # Original conversation identity is preserved.
        self.assertEqual(
            conversation["conversation_id"],
            original_id
        )

        # Previously saved answers remain unchanged.
        self.assertEqual(
            conversation["known_facts"]["in_home_control"],
            "yes"
        )
        self.assertEqual(
            conversation["known_facts"]["away_from_home_control"],
            "no"
        )

        # Only one new diagnostic answer is added.
        self.assertEqual(
            len(conversation["diagnostic_events"]),
            3
        )

        self.assertEqual(
            conversation["known_facts"]["cloud_status"],
            "Disconnected / Offline (Cloud Unreachable)"
        )

        # Unresolved support handoff is recorded.
        self.assertEqual(conversation["status"], "handed_off")
        self.assertIsNotNone(conversation["case_id"])

        # Final persistence must not duplicate previous answers.
        self.assertEqual(
            len(saved_conversations[-1]["diagnostic_events"]),
            3
        )

    def test_remote_control_resume_skips_conditional_questions_when_home_fails(self):
        conversation = create_conversation(
            intent="cloud_remote_control",
            matched_channels=["cloud_remote_control"]
        )

        original_id = conversation["conversation_id"]

        smartassist_main.record_question_asked(
            conversation,
            "in_home_control"
        )

        smartassist_main.record_answer(
            conversation,
            "in_home_control",
            "no",
            "customer",
            smartassist_main.sanitize_support_answer
        )

        with patch(
            "builtins.input",
            side_effect=["None", "2"]
        ) as mocked_input, patch.object(
            smartassist_main,
            "save_conversation"
        ) as save_mock, patch.object(
            smartassist_main,
            "save_support_case",
            return_value="test-case.json"
        ), redirect_stdout(StringIO()) as output:

            run_remote_control_diagnostic(conversation)

        self.assertEqual(mocked_input.call_count, 2)

        self.assertEqual(
            conversation["conversation_id"],
            original_id
        )

        self.assertEqual(
            conversation["known_facts"]["in_home_control"],
            "no"
        )

        self.assertNotIn(
            "away_from_home_control",
            conversation["known_facts"]
        )

        self.assertNotIn(
            "cloud_status",
            conversation["known_facts"]
        )

        self.assertEqual(
            len(conversation["diagnostic_events"]),
            1
        )

        self.assertEqual(conversation["status"], "handed_off")
        self.assertIsNotNone(conversation["case_id"])

        self.assertNotIn("Q2. Can you control", output.getvalue())
        self.assertNotIn("Q3. What cloud status", output.getvalue())

        save_mock.assert_called()

    def test_voice_resumes_from_saved_answers(self):
        conversation = create_conversation(
            intent="alexa_voice_control",
            matched_channels=["alexa_voice_control"]
        )

        original_id = conversation["conversation_id"]

        # Simulate two previously answered questions.
        for question, answer in [
            ("app_control_works", "Yes"),
            ("account_type", "registered"),
        ]:
            smartassist_main.record_question_asked(
                conversation,
                question
            )

            smartassist_main.record_answer(
                conversation,
                question,
                answer,
                "customer",
                smartassist_main.sanitize_support_answer
            )

        saved_conversations = []

        def capture_save(conversation_data, sanitizer):
            saved_conversations.append(
                deepcopy(conversation_data)
            )

        with patch(
            "builtins.input",
            side_effect=["2", "None", "2"]
        ) as mocked_input, patch.object(
            smartassist_main,
            "save_conversation",
            side_effect=capture_save
        ), patch.object(
            smartassist_main,
            "save_support_case",
            return_value="test-case.json"
        ), redirect_stdout(StringIO()):

            run_voice_diagnostic("alexa", conversation)

        # Only cloud status and support-handoff inputs were requested.
        self.assertEqual(mocked_input.call_count, 3)

        self.assertIn(
            "Enter choice (1-5):",
            mocked_input.call_args_list[0].args[0]
        )

        self.assertEqual(
            conversation["conversation_id"],
            original_id
        )

        # Previous answers remain unchanged.
        self.assertEqual(
            conversation["known_facts"]["app_control_works"],
            "Yes"
        )
        self.assertEqual(
            conversation["known_facts"]["account_type"],
            "registered"
        )

        # Only one new diagnostic event was created.
        self.assertEqual(
            len(conversation["diagnostic_events"]),
            3
        )

        self.assertEqual(
            conversation["known_facts"]["cloud_status"],
            "Disconnected / Offline (Cloud Unreachable)"
        )

        self.assertEqual(conversation["status"], "handed_off")
        self.assertIsNotNone(conversation["case_id"])

        self.assertEqual(
            len(saved_conversations[-1]["diagnostic_events"]),
            3
        )

    def test_google_home_resumes_from_saved_answers(self):
        conversation = create_conversation(
            intent="google_home_voice_control",
            matched_channels=["google_home_voice_control"]
        )

        original_id = conversation["conversation_id"]

        for question, answer in [
            ("app_control_works", "Yes"),
            ("account_type", "registered"),
        ]:
            smartassist_main.record_question_asked(
                conversation,
                question
            )

            smartassist_main.record_answer(
                conversation,
                question,
                answer,
                "customer",
                smartassist_main.sanitize_support_answer
            )

        with patch(
            "builtins.input",
            side_effect=["2", "None", "2"]
        ) as mocked_input, patch.object(
            smartassist_main,
            "save_conversation"
        ) as save_mock, patch.object(
            smartassist_main,
            "save_support_case",
            return_value="test-case.json"
        ), redirect_stdout(StringIO()) as output:

            run_voice_diagnostic("google home", conversation)

        self.assertEqual(mocked_input.call_count, 3)

        self.assertEqual(
            conversation["conversation_id"],
            original_id
        )

        self.assertEqual(
            conversation["known_facts"]["app_control_works"],
            "Yes"
        )

        self.assertEqual(
            conversation["known_facts"]["account_type"],
            "registered"
        )

        self.assertEqual(
            conversation["known_facts"]["cloud_status"],
            "Disconnected / Offline (Cloud Unreachable)"
        )

        self.assertEqual(
            len(conversation["diagnostic_events"]),
            3
        )

        self.assertEqual(conversation["status"], "handed_off")
        self.assertIsNotNone(conversation["case_id"])

        self.assertIn(
            "Selected assistant: Google Home",
            output.getvalue()
        )

        save_mock.assert_called()

    def test_voice_resume_skips_cloud_status_for_guest_account(self):
        conversation = create_conversation(
            intent="alexa_voice_control",
            matched_channels=["alexa_voice_control"]
        )

        original_id = conversation["conversation_id"]

        for question, answer in [
            ("app_control_works", "Yes"),
            ("account_type", "guest"),
        ]:
            smartassist_main.record_question_asked(
                conversation,
                question
            )

            smartassist_main.record_answer(
                conversation,
                question,
                answer,
                "customer",
                smartassist_main.sanitize_support_answer
            )

        with patch(
            "builtins.input",
            side_effect=["None", "2"]
        ) as mocked_input, patch.object(
            smartassist_main,
            "save_conversation"
        ) as save_mock, patch.object(
            smartassist_main,
            "save_support_case",
            return_value="test-case.json"
        ), redirect_stdout(StringIO()) as output:

            run_voice_diagnostic("alexa", conversation)

        self.assertEqual(mocked_input.call_count, 2)

        self.assertEqual(
            conversation["conversation_id"],
            original_id
        )

        self.assertEqual(
            conversation["known_facts"]["account_type"],
            "guest"
        )

        self.assertNotIn(
            "cloud_status",
            conversation["known_facts"]
        )

        self.assertEqual(
            len(conversation["diagnostic_events"]),
            2
        )

        self.assertEqual(conversation["status"], "handed_off")
        self.assertIsNotNone(conversation["case_id"])

        self.assertNotIn(
            "Q3. What cloud status",
            output.getvalue()
        )

        save_mock.assert_called()

    def test_voice_resume_skips_account_and_cloud_when_app_fails(self):
        conversation = create_conversation(
            intent="alexa_voice_control",
            matched_channels=["alexa_voice_control"]
        )

        original_id = conversation["conversation_id"]

        smartassist_main.record_question_asked(
            conversation,
            "app_control_works"
        )

        smartassist_main.record_answer(
            conversation,
            "app_control_works",
            "No",
            "customer",
            smartassist_main.sanitize_support_answer
        )

        with patch(
            "builtins.input",
            side_effect=["None", "2"]
        ) as mocked_input, patch.object(
            smartassist_main,
            "save_conversation"
        ) as save_mock, patch.object(
            smartassist_main,
            "save_support_case",
            return_value="test-case.json"
        ), redirect_stdout(StringIO()) as output:

            run_voice_diagnostic("alexa", conversation)

        self.assertEqual(mocked_input.call_count, 2)

        self.assertEqual(
            conversation["conversation_id"],
            original_id
        )

        self.assertEqual(
            conversation["known_facts"]["app_control_works"],
            "No"
        )

        self.assertNotIn(
            "account_type",
            conversation["known_facts"]
        )

        self.assertNotIn(
            "cloud_status",
            conversation["known_facts"]
        )

        self.assertEqual(
            len(conversation["diagnostic_events"]),
            1
        )

        self.assertEqual(conversation["status"], "handed_off")
        self.assertIsNotNone(conversation["case_id"])

        self.assertNotIn("Q2. What type of Sternet Smart account", output.getvalue())
        self.assertNotIn("Q3. What cloud status", output.getvalue())

        save_mock.assert_called()

    def test_remote_control_diagnostic_saves_answers_live(self):
        conversation = create_conversation(
            intent="cloud_remote_control",
            matched_channels=["cloud_remote_control"]
        )

        saved_conversations = []

        def capture_save(conversation_data, sanitizer):
            saved_conversations.append(
                deepcopy(conversation_data)
            )

        with patch(
            "builtins.input",
            side_effect=["1", "2", "2", "None", "2"]
        ), patch.object(
            smartassist_main,
            "save_conversation",
            side_effect=capture_save
        ), patch.object(
            smartassist_main,
            "save_support_case",
            return_value="test-case.json"
        ), redirect_stdout(StringIO()):

            run_remote_control_diagnostic(conversation)

        self.assertGreaterEqual(len(saved_conversations), 7)

        self.assertEqual(
            saved_conversations[0]["asked_questions"],
            ["in_home_control"]
        )
        self.assertEqual(
            saved_conversations[1]["known_facts"]["in_home_control"],
            "yes"
        )

        self.assertIn(
            "away_from_home_control",
            saved_conversations[2]["asked_questions"]
        )
        self.assertIn(
            "cloud_status",
            saved_conversations[4]["asked_questions"]
        )

        self.assertEqual(
            len(saved_conversations[-1]["diagnostic_events"]),
            3
        )
        self.assertIsNotNone(
            saved_conversations[-1]["case_id"]
        )

    def test_pairing_diagnostic_saves_answers_live(self):
        conversation = create_conversation(
            intent="pairing_setup",
            matched_channels=["pairing_setup"]
        )

        saved_conversations = []

        def capture_save(conversation_data, sanitizer):
            saved_conversations.append(
                deepcopy(conversation_data)
            )

        with patch(
            "builtins.input",
            side_effect=["1", "1", "1", "1", "None", "2"]
        ), patch.object(
            smartassist_main,
            "save_conversation",
            side_effect=capture_save
        ), patch.object(
            smartassist_main,
            "save_support_case",
            return_value="test-case.json"
        ), redirect_stdout(StringIO()):

            run_pairing_diagnostic(conversation)

        self.assertEqual(len(saved_conversations), 9)

        self.assertEqual(
            saved_conversations[0]["asked_questions"],
            ["2.4 GHz home Wi-Fi available"]
        )

        self.assertEqual(
            len(saved_conversations[-1]["diagnostic_events"]),
            4
        )
        self.assertEqual(
            len(saved_conversations[-1]["known_facts"]),
            4
        )
        self.assertIsNotNone(
            saved_conversations[-1]["case_id"]
        )

    def test_pairing_resumes_from_saved_answers(self):
        conversation = create_conversation(
            intent="pairing_setup",
            matched_channels=["pairing_setup"]
        )

        original_id = conversation["conversation_id"]

        previous_answers = [
            ("2.4 GHz home Wi-Fi available", "yes"),
            ("Home Wi-Fi WPA/WPA2 security", "yes"),
            ("ST_Smart hotspot visible", "yes"),
        ]

        for question, answer in previous_answers:
            smartassist_main.record_question_asked(
                conversation,
                question
            )

            smartassist_main.record_answer(
                conversation,
                question,
                answer,
                "customer",
                smartassist_main.sanitize_support_answer
            )

        saved_conversations = []

        def capture_save(conversation_data, sanitizer):
            saved_conversations.append(
                deepcopy(conversation_data)
            )

        with patch(
            "builtins.input",
            side_effect=["1", "None", "2"]
        ) as mocked_input, patch.object(
            smartassist_main,
            "save_conversation",
            side_effect=capture_save
        ), patch.object(
            smartassist_main,
            "save_support_case",
            return_value="test-case.json"
        ), redirect_stdout(StringIO()):

            run_pairing_diagnostic(conversation)

        # Only phone connection and support-handoff inputs are requested.
        self.assertEqual(mocked_input.call_count, 3)

        self.assertIn(
            "Enter choice (1-3):",
            mocked_input.call_args_list[0].args[0]
        )

        self.assertEqual(
            conversation["conversation_id"],
            original_id
        )

        # Previous answers remain unchanged.
        for question, answer in previous_answers:
            self.assertEqual(
                conversation["known_facts"][question],
                answer
            )

        # Only one new diagnostic answer is added.
        self.assertEqual(
            len(conversation["diagnostic_events"]),
            4
        )

        self.assertEqual(
            conversation["known_facts"]["Phone connected to ST_Smart"],
            "yes"
        )

        self.assertEqual(conversation["status"], "handed_off")
        self.assertIsNotNone(conversation["case_id"])

        # Support handoff does not duplicate previous answers.
        self.assertEqual(
            len(saved_conversations[-1]["diagnostic_events"]),
            4
        )

    def test_pairing_resume_skips_followup_questions_without_2_4ghz_wifi(self):
        conversation = create_conversation(
            intent="pairing_setup",
            matched_channels=["pairing_setup"]
        )

        original_id = conversation["conversation_id"]

        smartassist_main.record_question_asked(
            conversation,
            "2.4 GHz home Wi-Fi available"
        )

        smartassist_main.record_answer(
            conversation,
            "2.4 GHz home Wi-Fi available",
            "no",
            "customer",
            smartassist_main.sanitize_support_answer
        )

        with patch(
            "builtins.input",
            side_effect=["None", "2"]
        ) as mocked_input, patch.object(
            smartassist_main,
            "save_conversation"
        ) as save_mock, patch.object(
            smartassist_main,
            "save_support_case",
            return_value="test-case.json"
        ), redirect_stdout(StringIO()) as output:

            run_pairing_diagnostic(conversation)

        self.assertEqual(mocked_input.call_count, 2)

        self.assertEqual(
            conversation["conversation_id"],
            original_id
        )

        self.assertEqual(
            conversation["known_facts"]["2.4 GHz home Wi-Fi available"],
            "no"
        )

        self.assertNotIn(
            "Home Wi-Fi WPA/WPA2 security",
            conversation["known_facts"]
        )

        self.assertNotIn(
            "ST_Smart hotspot visible",
            conversation["known_facts"]
        )

        self.assertNotIn(
            "Phone connected to ST_Smart",
            conversation["known_facts"]
        )

        self.assertEqual(
            len(conversation["diagnostic_events"]),
            1
        )

        self.assertEqual(conversation["status"], "handed_off")
        self.assertIsNotNone(conversation["case_id"])

        self.assertNotIn("Q2.", output.getvalue())
        self.assertNotIn("Q3.", output.getvalue())
        self.assertNotIn("Q4.", output.getvalue())

        save_mock.assert_called()

    def test_pairing_resume_skips_hotspot_when_wifi_security_fails(self):
        conversation = create_conversation(
            intent="pairing_setup",
            matched_channels=["pairing_setup"]
        )

        original_id = conversation["conversation_id"]

        smartassist_main.record_question_asked(
            conversation,
            "2.4 GHz home Wi-Fi available"
        )

        smartassist_main.record_answer(
            conversation,
            "2.4 GHz home Wi-Fi available",
            "yes",
            "customer",
            smartassist_main.sanitize_support_answer
        )

        with patch(
            "builtins.input",
            side_effect=["2", "None", "2"]
        ) as mocked_input, patch.object(
            smartassist_main,
            "save_conversation"
        ) as save_mock, patch.object(
            smartassist_main,
            "save_support_case",
            return_value="test-case.json"
        ), redirect_stdout(StringIO()) as output:

            run_pairing_diagnostic(conversation)

        # Only security and support-handoff inputs are requested.
        self.assertEqual(mocked_input.call_count, 3)

        self.assertEqual(
            conversation["conversation_id"],
            original_id
        )

        self.assertEqual(
            conversation["known_facts"][
                "2.4 GHz home Wi-Fi available"
            ],
            "yes"
        )

        self.assertEqual(
            conversation["known_facts"][
                "Home Wi-Fi WPA/WPA2 security"
            ],
            "no"
        )

        self.assertNotIn(
            "ST_Smart hotspot visible",
            conversation["known_facts"]
        )

        self.assertNotIn(
            "Phone connected to ST_Smart",
            conversation["known_facts"]
        )

        self.assertEqual(
            len(conversation["diagnostic_events"]),
            2
        )

        self.assertEqual(conversation["status"], "handed_off")
        self.assertIsNotNone(conversation["case_id"])

        self.assertNotIn("Q3.", output.getvalue())
        self.assertNotIn("Q4.", output.getvalue())

        save_mock.assert_called()

    def test_pairing_resume_skips_phone_connection_when_hotspot_not_visible(self):
        conversation = create_conversation(
            intent="pairing_setup",
            matched_channels=["pairing_setup"]
        )

        original_id = conversation["conversation_id"]

        previous_answers = [
            ("2.4 GHz home Wi-Fi available", "yes"),
            ("Home Wi-Fi WPA/WPA2 security", "yes"),
            ("ST_Smart hotspot visible", "no"),
        ]

        for question, answer in previous_answers:
            smartassist_main.record_question_asked(
                conversation,
                question
            )

            smartassist_main.record_answer(
                conversation,
                question,
                answer,
                "customer",
                smartassist_main.sanitize_support_answer
            )

        with patch(
            "builtins.input",
            side_effect=["None", "2"]
        ) as mocked_input, patch.object(
            smartassist_main,
            "save_conversation"
        ) as save_mock, patch.object(
            smartassist_main,
            "save_support_case",
            return_value="test-case.json"
        ), redirect_stdout(StringIO()) as output:

            run_pairing_diagnostic(conversation)

        self.assertEqual(mocked_input.call_count, 2)

        self.assertEqual(
            conversation["conversation_id"],
            original_id
        )

        self.assertEqual(
            conversation["known_facts"]["ST_Smart hotspot visible"],
            "no"
        )

        self.assertNotIn(
            "Phone connected to ST_Smart",
            conversation["known_facts"]
        )

        self.assertEqual(
            len(conversation["diagnostic_events"]),
            3
        )

        self.assertEqual(conversation["status"], "handed_off")
        self.assertIsNotNone(conversation["case_id"])

        self.assertNotIn("Q4.", output.getvalue())

        save_mock.assert_called()

    def test_alexa_diagnostic_handoff(self):
        with patch(
            "builtins.input",
            side_effect=[
                "1",
                "1",
                "1",
                "Alexa rediscovery attempted; issue persists",
                "2"
            ]
        ):
            output = StringIO()

            with redirect_stdout(output):
                run_voice_diagnostic("alexa")

        result = output.getvalue()

        self.assertIn("approved Alexa-specific workflow", result)
        self.assertIn("SUPPORT CASE SUMMARY", result)
        self.assertIn("Needs human support review", result)

    def test_google_home_diagnostic_handoff(self):
        with patch(
            "builtins.input",
            side_effect=[
                "1",
                "1",
                "1",
                "Escalated for validated Google Home instructions",
                "2"
            ]
        ):
            output = StringIO()

            with redirect_stdout(output):
                run_voice_diagnostic("google home")

        result = output.getvalue()

        self.assertIn("Google Home recovery flow is separate", result)
        self.assertIn("SUPPORT CASE SUMMARY", result)
        self.assertIn("Needs human support review", result)

    def test_guest_voice_account_handoff(self):
        with patch(
            "builtins.input",
            side_effect=[
                "1",
                "2",
                "Referred to approved account support",
                "2"
            ]
        ):
            output = StringIO()

            with redirect_stdout(output):
                run_voice_diagnostic("alexa")

        result = output.getvalue()

        self.assertIn("Guest login is not eligible", result)
        self.assertIn("SUPPORT CASE SUMMARY", result)
        self.assertIn("Human support follow-up: True", result)



    def test_remote_diagnostic_handoff_unresolved(self):
        with patch(
            "builtins.input",
            side_effect=[
                "1",
                "2",
                "3",
                "Away-from-home test repeated; still failing",
                "2"
            ]
        ):
            output = StringIO()

            with redirect_stdout(output):
                run_remote_control_diagnostic()

        result = output.getvalue()

        self.assertIn("cloud connectivity is not confirmed", result.lower())
        self.assertIn("SUPPORT CASE SUMMARY", result)
        self.assertIn("Needs human support review", result)

    def test_remote_diagnostic_handoff_home_control_fails(self):
        with patch(
            "builtins.input",
            side_effect=[
                "2",
                "App control issue referred for investigation",
                "2"
            ]
        ):
            output = StringIO()

            with redirect_stdout(output):
                run_remote_control_diagnostic()

        result = output.getvalue()

        self.assertIn("app/device-control path first", result.lower())
        self.assertIn("SUPPORT CASE SUMMARY", result)
        self.assertIn("Human support follow-up: True", result)


    def test_pairing_diagnostic_handoff_unresolved(self):
        with patch(
            "builtins.input",
            side_effect=[
                "1",
                "1",
                "1",
                "1",
                "Home Wi-Fi selected but pairing still pending",
                "2"
            ]
        ):
            output = StringIO()

            with redirect_stdout(output):
                run_pairing_diagnostic()

        result = output.getvalue()

        self.assertIn("ST_Smart connection is confirmed", result)
        self.assertIn("SUPPORT CASE SUMMARY", result)
        self.assertIn("Needs human support review", result)

    def test_pairing_diagnostic_wifi_unavailable(self):
        with patch(
            "builtins.input",
            side_effect=[
                "2",
                "Checking router for a 2.4 GHz network",
                "2"
            ]
        ):
            output = StringIO()

            with redirect_stdout(output):
                run_pairing_diagnostic()

        result = output.getvalue()

        self.assertIn("2.4 GHz Wi-Fi", result)
        self.assertIn("SUPPORT CASE SUMMARY", result)
        self.assertIn("Human support follow-up: True", result)


    def test_support_summary_generates_case_id(self):
        summary = build_support_summary(
            "Alexa voice control",
            {"account": "registered"},
            "Use approved Alexa workflow.",
            "Rediscovery attempted.",
            "unresolved"
        )

        self.assertRegex(
            summary["case_id"],
            r"^SA-[A-F0-9]{8}$"
        )

    def test_support_summary_has_utc_timestamp(self):
        summary = build_support_summary(
            "Device pairing",
            {"wifi": "2.4 GHz"},
            "Select home Wi-Fi in the app.",
            "Pairing attempted.",
            "unresolved"
        )

        timestamp = datetime.fromisoformat(
            summary["created_at_utc"]
        )

        self.assertIsNotNone(timestamp.tzinfo)
        self.assertEqual(
            timestamp.utcoffset(),
            timezone.utc.utcoffset(timestamp)
        )

    def test_handoff_displays_case_reference(self):
        with patch(
            "builtins.input",
            side_effect=["No action attempted", "2"]
        ):
            output = StringIO()

            with redirect_stdout(output):
                run_support_handoff(
                    "Cloud remote control",
                    {"cloud_status": "Local / LAN Only"},
                    "Escalate for cloud investigation."
                )

        result = output.getvalue()

        self.assertRegex(result, r"Case ID: SA-[A-F0-9]{8}")
        self.assertIn("Created (UTC):", result)


    def test_support_case_json_export(self):
        summary = build_support_summary(
            "Alexa voice control",
            {"account": "registered"},
            "Use approved Alexa workflow.",
            "Rediscovery attempted.",
            "unresolved"
        )

        with TemporaryDirectory() as temp_dir:
            file_path = save_support_case(summary, temp_dir)

            self.assertTrue(file_path.exists())

            with file_path.open(encoding="utf-8") as file:
                saved_data = json.load(file)

            self.assertEqual(
                saved_data["case_id"],
                summary["case_id"]
            )
            self.assertEqual(
                saved_data["resolution_status"],
                "unresolved"
            )
    def test_support_case_failed_write_leaves_no_partial_file(self):
        from pathlib import Path

        summary = build_support_summary(
            "App control",
            {"affected_devices": "one"},
            "Approved recovery workflow.",
            "Not attempted",
            "unresolved"
        )

        with TemporaryDirectory() as temp_dir:
            case_path = (
                Path(temp_dir) / f"{summary['case_id']}.json"
            )

            temporary_path = Path(str(case_path) + ".tmp")

            with patch(
                "backend.main.json.dump",
                side_effect=TypeError("Simulated serialization failure")
            ):
                with self.assertRaises(TypeError):
                    save_support_case(summary, temp_dir)

            self.assertFalse(case_path.exists())
            self.assertFalse(temporary_path.exists())

    def test_support_case_replace_failure_leaves_no_partial_file(self):
        from pathlib import Path

        summary = build_support_summary(
            "App control",
            {"affected_devices": "one"},
            "Approved recovery workflow.",
            "Not attempted",
            "unresolved"
        )

        with TemporaryDirectory() as temp_dir:
            case_path = (
                Path(temp_dir) / f"{summary['case_id']}.json"
            )

            temporary_path = Path(str(case_path) + ".tmp")

            with patch.object(
                Path,
                "replace",
                side_effect=OSError("Simulated replacement failure")
            ):
                with self.assertRaises(OSError):
                    save_support_case(summary, temp_dir)

            self.assertFalse(case_path.exists())
            self.assertFalse(temporary_path.exists())

    def test_load_support_case_reads_saved_json(self):
        from backend.main import load_support_case

        summary = build_support_summary(
            "Alexa voice control",
            {"account": "registered"},
            "Use approved Alexa workflow.",
            "Rediscovery attempted.",
            "unresolved"
        )

        summary["conversation_id"] = "CONV-AAAAAAAAAAAA"
        summary["linkage_status"] = "pending"

        with TemporaryDirectory() as temp_dir:
            save_support_case(summary, temp_dir)

            loaded = load_support_case(
                summary["case_id"],
                temp_dir
            )

        self.assertEqual(
            loaded["case_id"],
            summary["case_id"]
        )

        self.assertEqual(
            loaded["conversation_id"],
            "CONV-AAAAAAAAAAAA"
        )

        self.assertEqual(
            loaded["linkage_status"],
            "pending"
        )

        self.assertEqual(
            loaded["diagnostic_answers"],
            summary["diagnostic_answers"]
        )

    def test_list_pending_support_cases_excludes_linked_and_legacy(self):
        from backend.main import list_pending_support_cases

        pending_case = build_support_summary(
            "App control",
            {"affected_devices": "one"},
            "Approved recovery workflow.",
            "Not attempted",
            "unresolved"
        )
        pending_case["conversation_id"] = "CONV-AAAAAAAAAAAA"
        pending_case["linkage_status"] = "pending"

        linked_case = build_support_summary(
            "Alexa voice control",
            {"account": "registered"},
            "Approved Alexa workflow.",
            "Rediscovery attempted.",
            "unresolved"
        )
        linked_case["conversation_id"] = "CONV-BBBBBBBBBBBB"
        linked_case["linkage_status"] = "linked"

        legacy_case = build_support_summary(
            "Google Home voice control",
            {},
            "Approved Google Home workflow.",
            "Not attempted",
            "unresolved"
        )

        with TemporaryDirectory() as temp_dir:
            save_support_case(pending_case, temp_dir)
            save_support_case(linked_case, temp_dir)
            save_support_case(legacy_case, temp_dir)

            pending_ids = list_pending_support_cases(temp_dir)

        self.assertEqual(
            pending_ids,
            [pending_case["case_id"]]
        )

        self.assertNotIn(
            linked_case["case_id"],
            pending_ids
        )

        self.assertNotIn(
            legacy_case["case_id"],
            pending_ids
        )
    def test_batch_recovery_processes_pending_cases_independently(self):
        from pathlib import Path

        from backend.main import recover_all_pending_support_cases

        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"]
        )

        valid_id = conversation["conversation_id"]
        missing_id = "CONV-BBBBBBBBBBBB"

        with TemporaryDirectory() as directory:
            conversation_dir = Path(directory) / "conversations"
            support_dir = Path(directory) / "support_cases"

            conversation_dir.mkdir(parents=True)

            smartassist_main.save_conversation(
                conversation,
                smartassist_main.sanitize_support_answer,
                conversation_dir
            )

            valid_case = build_support_summary(
                "App control",
                {"affected_devices": "one"},
                "Approved recovery workflow.",
                "Not attempted",
                "unresolved"
            )

            valid_case["conversation_id"] = valid_id
            valid_case["linkage_status"] = "pending"

            missing_case = build_support_summary(
                "Alexa voice control",
                {"account": "registered"},
                "Approved Alexa workflow.",
                "Not attempted",
                "unresolved"
            )

            missing_case["conversation_id"] = missing_id
            missing_case["linkage_status"] = "pending"

            save_support_case(valid_case, support_dir)
            save_support_case(missing_case, support_dir)

            report = recover_all_pending_support_cases(
                support_dir,
                conversation_dir
            )

            recovered_conversation = (
                smartassist_main.load_conversation(
                    valid_id,
                    conversation_dir
                )
            )

            saved_valid_case = smartassist_main.load_support_case(
                valid_case["case_id"],
                support_dir
            )

            saved_missing_case = smartassist_main.load_support_case(
                missing_case["case_id"],
                support_dir
            )

        self.assertEqual(
            report["recovered_case_ids"],
            [valid_case["case_id"]]
        )

        self.assertEqual(
            [
                item["case_id"]
                for item in report["failed_cases"]
            ],
            [missing_case["case_id"]]
        )

        self.assertEqual(
            recovered_conversation["case_id"],
            valid_case["case_id"]
        )

        self.assertEqual(
            saved_valid_case["linkage_status"],
            "linked"
        )

        self.assertEqual(
            saved_missing_case["linkage_status"],
            "pending"
        )

    def test_batch_recovery_continues_after_corrupted_support_case(self):
        import json
        import tempfile
        from pathlib import Path

        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"]
        )

        conversation_id = conversation["conversation_id"]

        with tempfile.TemporaryDirectory() as directory:
            conversation_dir = Path(directory) / "conversations"
            support_dir = Path(directory) / "support_cases"

            conversation_dir.mkdir(parents=True)
            support_dir.mkdir(parents=True)

            smartassist_main.save_conversation(
                conversation,
                smartassist_main.sanitize_support_answer,
                conversation_dir
            )

            valid_case = build_support_summary(
                "App control",
                {"affected_devices": "one"},
                "Approved recovery workflow.",
                "Not attempted",
                "unresolved"
            )

            valid_case["conversation_id"] = conversation_id
            valid_case["linkage_status"] = "pending"

            save_support_case(valid_case, support_dir)

            corrupted_case_id = "SA-00000000"
            corrupted_path = (
                support_dir / f"{corrupted_case_id}.json"
            )
            corrupted_path.write_text(
                '{"case_id":',
                encoding="utf-8"
            )

            report = smartassist_main.recover_all_pending_support_cases(
                support_dir,
                conversation_dir
            )

            recovered_conversation = smartassist_main.load_conversation(
                conversation_id,
                conversation_dir
            )

            linked_case = smartassist_main.load_support_case(
                valid_case["case_id"],
                support_dir
            )

            self.assertTrue(corrupted_path.is_file())

            self.assertEqual(
                corrupted_path.read_text(encoding="utf-8"),
                '{"case_id":'
            )

        self.assertEqual(
            report["recovered_case_ids"],
            [valid_case["case_id"]]
        )

        self.assertEqual(
            [
                item["case_id"]
                for item in report["failed_cases"]
            ],
            [corrupted_case_id]
        )

        self.assertEqual(
            linked_case["linkage_status"],
            "linked"
        )

        self.assertEqual(
            recovered_conversation["case_id"],
            valid_case["case_id"]
        )


    def test_recover_pending_case_updates_saved_conversation(self):
        import tempfile

        from pathlib import Path
        from backend.main import recover_pending_support_case

        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"]
        )

        diagnostic_answers = {
            "affected_devices": "one",
            "2.4GHz_home_wifi": "yes",
        }

        with tempfile.TemporaryDirectory() as directory:
            conversation_dir = Path(directory) / "conversations"
            support_dir = Path(directory) / "support_cases"

            conversation_dir.mkdir(parents=True)

            # Save the original active conversation.
            smartassist_main.save_conversation(
                conversation,
                smartassist_main.sanitize_support_answer,
                conversation_dir
            )

            # Simulate a support case saved before conversation linkage.
            summary = build_support_summary(
                "Sternet Smart app control",
                diagnostic_answers,
                "Approved recovery workflow.",
                "Not attempted",
                "unresolved"
            )

            summary["conversation_id"] = conversation["conversation_id"]
            summary["linkage_status"] = "pending"

            smartassist_main.save_support_case(
                summary,
                support_dir
            )

            recovered = recover_pending_support_case(
                summary["case_id"],
                support_dir,
                conversation_dir
            )

            loaded_conversation = (
                smartassist_main.load_conversation(
                    conversation["conversation_id"],
                    conversation_dir
                )
            )

            loaded_case = smartassist_main.load_support_case(
                summary["case_id"],
                support_dir
            )

        self.assertEqual(
            loaded_conversation["case_id"],
            summary["case_id"]
        )

        self.assertEqual(
            loaded_conversation["status"],
            "handed_off"
        )

        self.assertEqual(
            loaded_conversation["known_facts"],
            diagnostic_answers
        )

        self.assertEqual(
            loaded_case["linkage_status"],
            "linked"
        )

        self.assertEqual(
            recovered["case_id"],
            summary["case_id"]
        )

        self.assertEqual(
            len(loaded_conversation["diagnostic_events"]),
            2
        )

    def test_recovery_retries_linkage_without_duplicate_events(self):
        import json
        import tempfile
        from pathlib import Path

        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"]
        )

        conversation_id = conversation["conversation_id"]

        diagnostic_answers = {
            "affected_devices": "one",
            "2.4GHz_home_wifi": "yes",
        }

        with tempfile.TemporaryDirectory() as directory:
            conversation_dir = Path(directory) / "conversations"
            support_dir = Path(directory) / "support_cases"

            conversation_dir.mkdir(parents=True)

            smartassist_main.save_conversation(
                conversation,
                smartassist_main.sanitize_support_answer,
                conversation_dir
            )

            summary = build_support_summary(
                "Sternet Smart app control",
                diagnostic_answers,
                "Approved recovery workflow.",
                "Not attempted",
                "unresolved"
            )

            summary["conversation_id"] = conversation_id
            summary["linkage_status"] = "pending"

            smartassist_main.save_support_case(
                summary,
                support_dir
            )

            # Simulate failure after the conversation has been saved.
            with patch.object(
                smartassist_main,
                "mark_support_case_linked",
                side_effect=OSError("Simulated linkage failure")
            ):
                with self.assertRaises(OSError):
                    smartassist_main.recover_pending_support_case(
                        summary["case_id"],
                        support_dir,
                        conversation_dir
                    )

            # Conversation must already be safely persisted.
            saved_conversation = smartassist_main.load_conversation(
                conversation_id,
                conversation_dir
            )

            pending_case = smartassist_main.load_support_case(
                summary["case_id"],
                support_dir
            )

            self.assertEqual(
                saved_conversation["case_id"],
                summary["case_id"]
            )

            self.assertEqual(
                saved_conversation["status"],
                "handed_off"
            )

            self.assertEqual(
                len(saved_conversation["diagnostic_events"]),
                2
            )

            self.assertEqual(
                pending_case["linkage_status"],
                "pending"
            )

            # Retry recovery without the simulated failure.
            recovered = smartassist_main.recover_pending_support_case(
                summary["case_id"],
                support_dir,
                conversation_dir
            )

            final_conversation = smartassist_main.load_conversation(
                conversation_id,
                conversation_dir
            )

            final_case = smartassist_main.load_support_case(
                summary["case_id"],
                support_dir
            )

        self.assertEqual(
            recovered["linkage_status"],
            "linked"
        )

        self.assertEqual(
            final_case["linkage_status"],
            "linked"
        )

        self.assertEqual(
            final_conversation["case_id"],
            summary["case_id"]
        )

        self.assertEqual(
            final_conversation["status"],
            "handed_off"
        )

        # Retrying must not duplicate diagnostic history.
        self.assertEqual(
            len(final_conversation["diagnostic_events"]),
            2
        )

    def test_recover_already_linked_case_is_idempotent(self):
        import tempfile
        from pathlib import Path

        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"]
        )

        conversation_id = conversation["conversation_id"]

        diagnostic_answers = {
            "affected_devices": "one",
            "2.4GHz_home_wifi": "yes",
        }

        with tempfile.TemporaryDirectory() as directory:
            conversation_dir = Path(directory) / "conversations"
            support_dir = Path(directory) / "support_cases"
            conversation_dir.mkdir(parents=True)

            smartassist_main.save_conversation(
                conversation,
                smartassist_main.sanitize_support_answer,
                conversation_dir
            )

            summary = build_support_summary(
                "Sternet Smart app control",
                diagnostic_answers,
                "Approved recovery workflow.",
                "Not attempted",
                "unresolved"
            )

            summary["conversation_id"] = conversation_id
            summary["linkage_status"] = "pending"

            smartassist_main.save_support_case(
                summary,
                support_dir
            )

            smartassist_main.recover_pending_support_case(
                summary["case_id"],
                support_dir,
                conversation_dir
            )

            first_state = smartassist_main.load_conversation(
                conversation_id,
                conversation_dir
            )

            first_case = smartassist_main.load_support_case(
                summary["case_id"],
                support_dir
            )

            # Repeating recovery must be a no-op.
            second_case = smartassist_main.recover_pending_support_case(
                summary["case_id"],
                support_dir,
                conversation_dir
            )

            second_state = smartassist_main.load_conversation(
                conversation_id,
                conversation_dir
            )

        self.assertEqual(second_case, first_case)
        self.assertEqual(second_state, first_state)
        self.assertEqual(second_case["linkage_status"], "linked")
        self.assertEqual(second_state["case_id"], summary["case_id"])
        self.assertEqual(len(second_state["diagnostic_events"]), 2)
        self.assertEqual(second_state["status"], "handed_off")

    def test_recovery_rejects_conflicting_diagnostic_answers(self):
        import tempfile
        from pathlib import Path

        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"]
        )

        conversation_id = conversation["conversation_id"]

        smartassist_main.record_question_asked(
            conversation,
            "affected_devices"
        )

        smartassist_main.record_answer(
            conversation,
            "affected_devices",
            "one",
            "customer",
            smartassist_main.sanitize_support_answer
        )

        original_state = deepcopy(conversation)

        diagnostic_answers = {
            "affected_devices": "multiple",
        }

        with tempfile.TemporaryDirectory() as directory:
            conversation_dir = Path(directory) / "conversations"
            support_dir = Path(directory) / "support_cases"
            conversation_dir.mkdir(parents=True)

            smartassist_main.save_conversation(
                conversation,
                smartassist_main.sanitize_support_answer,
                conversation_dir
            )

            summary = build_support_summary(
                "Sternet Smart app control",
                diagnostic_answers,
                "Approved recovery workflow.",
                "Not attempted",
                "unresolved"
            )

            summary["conversation_id"] = conversation_id
            summary["linkage_status"] = "pending"

            smartassist_main.save_support_case(
                summary,
                support_dir
            )

            with self.assertRaisesRegex(
                ValueError,
                "conflicts with saved conversation"
            ):
                smartassist_main.recover_pending_support_case(
                    summary["case_id"],
                    support_dir,
                    conversation_dir
                )

            loaded_conversation = smartassist_main.load_conversation(
                conversation_id,
                conversation_dir
            )

            loaded_case = smartassist_main.load_support_case(
                summary["case_id"],
                support_dir
            )

        self.assertEqual(
            loaded_conversation["known_facts"]["affected_devices"],
            "one"
        )

        self.assertEqual(
            loaded_conversation,
            original_state
        )

        self.assertEqual(
            loaded_case["linkage_status"],
            "pending"
        )

        self.assertEqual(
            loaded_case["diagnostic_answers"]["affected_devices"],
            "multiple"
        )

    def test_support_case_export_rejects_invalid_id(self):
        summary = build_support_summary(
            "Device pairing",
            {},
            "Check pairing.",
            "Not attempted",
            "unresolved"
        )

        summary["case_id"] = "../invalid"

        with TemporaryDirectory() as temp_dir:
            with self.assertRaises(ValueError):
                save_support_case(summary, temp_dir)

    def test_support_case_export_prevents_overwrite(self):
        summary = build_support_summary(
            "App control",
            {},
            "Check device status.",
            "Not attempted",
            "unresolved"
        )

        with TemporaryDirectory() as temp_dir:
            save_support_case(summary, temp_dir)

            with self.assertRaises(FileExistsError):
                save_support_case(summary, temp_dir)

    def test_mark_support_case_linked_is_idempotent(self):
        import json
        from backend.main import mark_support_case_linked

        summary = build_support_summary(
            "App control",
            {"affected_devices": "one"},
            "Approved recovery workflow.",
            "Not attempted",
            "unresolved"
        )

        summary["conversation_id"] = "CONV-AAAAAAAAAAAA"
        summary["linkage_status"] = "pending"

        with TemporaryDirectory() as temp_dir:
            case_path = save_support_case(summary, temp_dir)

            # First call confirms the linkage.
            mark_support_case_linked(
                summary["case_id"],
                case_path
            )

            with case_path.open(encoding="utf-8") as file:
                first_saved_state = json.load(file)

            self.assertEqual(
                first_saved_state["linkage_status"],
                "linked"
            )

            self.assertEqual(
                first_saved_state["conversation_id"],
                "CONV-AAAAAAAAAAAA"
            )

            self.assertTrue(
                first_saved_state["linkage_updated_at_utc"]
            )

            # Second call must leave the linked record unchanged.
            mark_support_case_linked(
                summary["case_id"],
                case_path
            )

            with case_path.open(encoding="utf-8") as file:
                second_saved_state = json.load(file)

            self.assertEqual(
                second_saved_state,
                first_saved_state
            )

    def test_failed_linkage_update_preserves_pending_case(self):
        import json
        from pathlib import Path
        from unittest.mock import patch
        from backend.main import mark_support_case_linked

        summary = build_support_summary(
            "App control",
            {"affected_devices": "one"},
            "Approved recovery workflow.",
            "Not attempted",
            "unresolved"
        )

        summary["conversation_id"] = "CONV-AAAAAAAAAAAA"
        summary["linkage_status"] = "pending"

        with TemporaryDirectory() as temp_dir:
            case_path = save_support_case(summary, temp_dir)
            temporary_path = Path(str(case_path) + ".tmp")

            with patch.object(
                Path,
                "replace",
                side_effect=OSError("Simulated linkage update failure")
            ):
                with self.assertRaises(OSError):
                    mark_support_case_linked(
                        summary["case_id"],
                        case_path
                    )

            with case_path.open(encoding="utf-8") as file:
                saved_case = json.load(file)

            self.assertEqual(
                saved_case["linkage_status"],
                "pending"
            )

            self.assertEqual(
                saved_case["conversation_id"],
                "CONV-AAAAAAAAAAAA"
            )

            self.assertFalse(temporary_path.exists())

    def test_support_case_ids_are_unique(self):
        first = build_support_summary(
            "Alexa voice control",
            {},
            "Check Alexa.",
            "Not attempted",
            "unresolved"
        )

        second = build_support_summary(
            "Google Home voice control",
            {},
            "Check Google Home.",
            "Not attempted",
            "unresolved"
        )

        self.assertNotEqual(
            first["case_id"],
            second["case_id"]
        )

    def test_successful_clarification_routes_to_alexa(self):
        responses = [
            make_main_classification(
                "multiple_or_unclear",
                True,
                "Which control method is failing?"
            ),
            make_main_classification("alexa_voice_control")
        ]

        with patch(
            "builtins.input",
            side_effect=[
                "1",
                "My smart light is not working.",
                "Alexa cannot control it, but the app works."
            ]
        ), patch.object(
            smartassist_main,
            "classify_customer_message_gemini",
            side_effect=responses
        ) as classifier, patch.object(
            smartassist_main,
            "run_voice_diagnostic"
        ) as voice, redirect_stdout(StringIO()):

            smartassist_main.main()

        self.assertEqual(classifier.call_count, 2)
        voice.assert_called_once()
        self.assertEqual(voice.call_args.args[0], "alexa")
        self.assertIsNotNone(voice.call_args.args[1])
        self.assertEqual(
    voice.call_args.args[1]["intent"],
    "alexa_voice_control"
)

    def test_unresolved_clarification_shows_manual_menu(self):
        unclear = make_main_classification(
            "multiple_or_unclear",
            True,
            "Which control method is failing?"
        )

        with patch(
            "builtins.input",
            side_effect=[
                "1",
                "My light is not working.",
                "I don't know.",
                "3"
            ]
        ), patch.object(
            smartassist_main,
            "classify_customer_message_gemini",
            side_effect=[unclear, unclear]
        ) as classifier, patch.object(
            smartassist_main,
            "run_voice_diagnostic"
        ) as voice, redirect_stdout(StringIO()) as output:

            smartassist_main.main()

        self.assertEqual(classifier.call_count, 2)
        self.assertIn("TRADITIONAL ISSUE MENU", output.getvalue())
        voice.assert_called_once()
        self.assertEqual(voice.call_args.args[0], "alexa")
        self.assertIsNotNone(voice.call_args.args[1])
        self.assertEqual(
             voice.call_args.args[1]["intent"],
            "alexa_voice_control"
        )

    def test_gemini_failure_falls_back_to_manual_menu(self):
        with patch(
            "builtins.input",
            side_effect=[
                "1",
                "My light is not working.",
                "4"
            ]
        ), patch.object(
            smartassist_main,
            "classify_customer_message_gemini",
            side_effect=smartassist_main.IntentClassificationError(
                "Simulated API failure"
            )
        ), patch.object(
            smartassist_main,
            "run_voice_diagnostic"
        ) as voice, redirect_stdout(StringIO()):

            smartassist_main.main()

        voice.assert_called_once()
        self.assertEqual(voice.call_args.args[0], "google home")
        self.assertIsNotNone(voice.call_args.args[1])
        self.assertEqual(
            voice.call_args.args[1]["intent"],
            "google_home_voice_control"
        )

    def test_direct_manual_selection_routes_to_alexa(self):
        with patch(
            "builtins.input",
            side_effect=["2", "3"]
        ), patch.object(
            smartassist_main,
            "classify_customer_message_gemini"
        ) as classifier, patch.object(
            smartassist_main,
            "run_voice_diagnostic"
        ) as voice, redirect_stdout(StringIO()):

            smartassist_main.main()

        classifier.assert_not_called()
        voice.assert_called_once()
        self.assertEqual(voice.call_args.args[0], "alexa")
        self.assertIsNotNone(voice.call_args.args[1])
        self.assertEqual(
            voice.call_args.args[1]["intent"],
            "alexa_voice_control"
        )

    def test_support_summary_redacts_password_from_answers(self):
        summary = build_support_summary(
            "App control",
            {"network_details": "Wi-Fi password: abc123"},
            "Check device status.",
            "No action attempted",
            "unresolved"
        )

        self.assertNotIn(
            "abc123",
            str(summary)
        )

        self.assertIn(
            "[REDACTED]",
            str(summary)
        )

    def test_support_summary_redacts_sensitive_question_answers(self):
        summary = build_support_summary(
            "Device pairing",
            {"Wi-Fi password": "mysecret123"},
            "Continue approved pairing workflow.",
            "No action attempted",
            "unresolved"
        )

        self.assertEqual(
            summary["diagnostic_answers"]["Wi-Fi password"],
            "[REDACTED]"
        )

    def test_support_summary_preserves_normal_diagnostic_answers(self):
        summary = build_support_summary(
            "App control",
            {"cloud_status": "Connected / Online"},
            "Check device status.",
            "Device restarted successfully",
            "resolved"
        )

        self.assertEqual(
            summary["diagnostic_answers"]["cloud_status"],
            "Connected / Online"
        )

        self.assertEqual(
            summary["action_attempted"],
            "Device restarted successfully"
        )


    def test_mandatory_escalation_overrides_resolved_status(self):
        summary = build_support_summary(
            "Electrical safety",
            {"customer_report": "Burning smell"},
            "Stop troubleshooting and escalate immediately.",
            "Troubleshooting stopped.",
            "resolved",
            mandatory_escalation=True
        )

        self.assertEqual(summary["resolution_status"], "resolved")
        self.assertEqual(
            summary["case_status"],
            "Needs human support review"
        )
        self.assertTrue(summary["support_follow_up_required"])
        self.assertTrue(summary["mandatory_escalation"])

    def test_mandatory_escalation_requires_boolean(self):
        with self.assertRaises(TypeError):
            build_support_summary(
                "Electrical safety",
                {},
                "Escalate for human review.",
                "Not attempted",
                "unresolved",
                mandatory_escalation="yes"
            )

    def test_existing_support_summary_defaults_to_no_mandatory_escalation(self):
        summary = build_support_summary(
            "App control",
            {"cloud_status": "Connected / Online"},
            "Check device status.",
            "Device control restored.",
            "resolved"
        )

        self.assertFalse(summary["mandatory_escalation"])
        self.assertFalse(summary["support_follow_up_required"])
        self.assertEqual(summary["case_status"], "Resolved")

    def test_handoff_preserves_mandatory_escalation_when_resolved(self):
        with patch(
            "builtins.input",
            side_effect=[
                "Customer reports that the issue is resolved",
                "1"
            ]
        ), patch(
            "main.save_support_case"
        ) as save_case, redirect_stdout(StringIO()) as output:

            summary = run_support_handoff(
                "Electrical safety",
                {"customer_report": "Burning smell"},
                "Stop troubleshooting and escalate immediately.",
                mandatory_escalation=True
            )

        self.assertEqual(summary["resolution_status"], "resolved")

        self.assertEqual(
            summary["case_status"],
            "Needs human support review"
        )

        self.assertTrue(summary["mandatory_escalation"])
        self.assertTrue(summary["support_follow_up_required"])

        save_case.assert_called_once_with(summary)

        self.assertIn(
            "Human support follow-up: True",
            output.getvalue()
        )

    def test_initial_burning_smell_bypasses_gemini(self):
        customer_message = (
            "There is a burning smell from my lighting controller."
        )

        with patch(
            "builtins.input",
            side_effect=["1", customer_message]
        ), patch(
            "main.run_critical_safety_handoff"
        ) as safety_handoff, patch(
            "main.classify_customer_message_gemini"
        ) as classifier, redirect_stdout(StringIO()):

            smartassist_main.main()

        safety_handoff.assert_called_once_with(customer_message)
        classifier.assert_not_called()

    def test_safety_issue_in_clarification_bypasses_second_gemini_call(self):
        initial_message = "My light is not working properly."
        clarification = "I can smell smoke from the controller."

        classification = {
            "intent": "multiple_or_unclear",
            "matched_channels": [],
            "confidence": "high",
            "needs_clarification": True,
            "clarifying_question": "Can you describe the problem?",
            "reason": "The complaint is unclear."
        }

        expected_handoff_message = (
            f"Original customer message: {initial_message}\n"
            f"Customer clarification: {clarification}"
        )

        with patch(
            "builtins.input",
            side_effect=["1", initial_message, clarification]
        ), patch(
            "main.classify_customer_message_gemini",
            return_value=classification
        ) as classifier, patch(
            "main.run_critical_safety_handoff"
        ) as safety_handoff, redirect_stdout(StringIO()):

            smartassist_main.main()

        classifier.assert_called_once_with(initial_message)

        safety_handoff.assert_called_once_with(
            expected_handoff_message
        )

    def test_safety_detector_handles_negation_and_context(self):
        test_cases = [
            (
                "There is a burning smell from my controller.",
                True
            ),
            (
                "The controller smells burnt.",
                True
            ),
            (
                "Smoke is coming from my lighting device.",
                True
            ),
            (
                "I see sparks near the switch.",
                True
            ),
            (
                "There is no smoke or sparks.",
                False
            ),
            (
                "The controller is not overheating.",
                False
            ),
            (
                "I want to run a smoke test in the app.",
                False
            ),
            (
                "The manual mentions fire safety.",
                False
            ),
            (
                "My app device card is disabled.",
                False
            ),
            (
                "The controller is melting.",
                True
            ),
            (
                "There is no smoke, but I can smell burning.",
                True
            ),
        ]

        for message, expected in test_cases:
            with self.subTest(message=message):
                actual = smartassist_main.detect_critical_safety_issue(
                    message
                )

                self.assertEqual(
                    actual,
                    expected,
                    msg=f"Unexpected safety result for: {message}"
                )


    def test_advanced_safety_language_scenarios(self):
        test_cases = [
            ("The controller is smoking.", True),
            ("The power module is sparking.", True),
            ("Smoke is not coming out of the controller.", False),
            ("There are no signs of overheating.", False),
            ("The manual says the word smoke appears in the warning section.", False),
            ("The support article mentions sparks as an example.", False),
            ("There is smoke from the controller, but no sparks.", True),
            ("Smoke test completed successfully in the app.", False),
            ("There is no burning smell, but the controller is melting.", True),
            ("The controller is very hot to touch.", True),
            ("The controller smells like burning plastic.", True),
            ("The controller was reported to be smoking yesterday.", True),
        ]

        for message, expected in test_cases:
            with self.subTest(message=message):
                actual = smartassist_main.detect_critical_safety_issue(
                    message
                )

                self.assertEqual(
                    actual,
                    expected,
                    msg=f"Unexpected safety result: {message}"
                )

    def test_credential_redaction_handles_multiple_formats(self):
        test_cases = [
            (
                "network_details",
                "Wi-Fi password: testWifi123",
                "testWifi123",
                True
            ),
            (
                "support_notes",
                "The password is testPass123.",
                "testPass123",
                True
            ),
            (
                "api_config",
                "API key: test-api-key-123",
                "test-api-key-123",
                True
            ),
            (
                "session_details",
                "access_token=sample-token-123",
                "sample-token-123",
                True
            ),
            (
                "wifi_details",
                "SSID HomeNet, passcode: 123456",
                "123456",
                True
            ),
            (
                "Wi-Fi password",
                "testWifi123",
                "testWifi123",
                True
            ),
            (
                "customer_notes",
                "The customer uses guest login.",
                "guest login",
                False
            ),
                        (
                "wifi_password",
                "superSecret123",
                "superSecret123",
                True
            ),
            (
                "customer_password",
                "customerSecret123",
                "customerSecret123",
                True
            ),
                        (
                "refresh_token",
                "refresh-token-123",
                "refresh-token-123",
                True
            ),
            (
                "session_token",
                "session-token-456",
                "session-token-456",
                True
            ),
            (
                "auth_token",
                "auth-token-789",
                "auth-token-789",
                True
            ),
            (
                "bearer_token",
                "bearer-token-123",
                "bearer-token-123",
                True
            ),
            (
                "client_secret",
                "client-secret-456",
                "client-secret-456",
                True
            ),
            (
                "Authorization",
                "Bearer eyJhbGciOiJIUzI1NiJ9",
                "eyJhbGciOiJIUzI1NiJ9",
                True
            ),
            (
                "notes",
                "Authorization: Bearer sample-access-token",
                "sample-access-token",
                True
            ),
            (
                "notes",
                "refresh_token=refresh-secret-123",
                "refresh-secret-123",
                True
            ),
        ]

        for question, answer, sensitive_value, should_redact in test_cases:
            with self.subTest(question=question):
                result = smartassist_main.sanitize_support_answer(
                    question,
                    answer
                )

                if should_redact:
                    self.assertNotIn(sensitive_value, result)
                    self.assertIn("[REDACTED]", result)
                else:
                    self.assertIn(sensitive_value, result)

    def test_support_case_json_never_stores_credentials(self):
        summary = build_support_summary(
            "App control",
            {
                "wifi_password": "superSecret123",
                "notes": "Authorization: Bearer sample-access-token",
                "session": "refresh_token=refresh-secret-123"
            },
            "Check device status.",
            "session_token: session-secret-123",
            "unresolved"
        )

        with TemporaryDirectory() as temp_dir:
            saved_path = save_support_case(
                summary,
                output_dir=temp_dir
            )

            with open(saved_path, "r", encoding="utf-8") as file:
                saved_content = file.read()

        sensitive_values = [
            "superSecret123",
            "sample-access-token",
            "refresh-secret-123",
            "session-secret-123"
        ]

        for secret in sensitive_values:
            self.assertNotIn(secret, saved_content)

        self.assertIn("[REDACTED]", saved_content)

    def test_support_summary_redacts_credentials_from_all_text_fields(self):
        summary = build_support_summary(
            "Authorization: Bearer issue-token-123",
            {"customer_note": "Normal diagnostic information"},
            "Use API key: recommendation-secret",
            "refresh_token=action-secret",
            "unresolved"
        )

        serialized = json.dumps(summary)

        sensitive_values = [
            "issue-token-123",
            "recommendation-secret",
            "action-secret"
        ]

        for secret in sensitive_values:
            self.assertNotIn(secret, serialized)

        self.assertIn("[REDACTED]", serialized)

        self.assertIn(
            "Normal diagnostic information",
            serialized
        )

    def test_safety_detector_handles_malformed_inputs(self):
        test_cases = [
            (None, False),
            ("", False),
            ("   ", False),
            (12345, False),
            (0, False),
            ([], False),
            ({}, False),
            ("My app is not responding.", False),
            ("There is smoke coming from my controller.", True),
        ]

        for message, expected in test_cases:
            with self.subTest(message=repr(message)):
                actual = smartassist_main.detect_critical_safety_issue(
                    message
                )

                self.assertEqual(actual, expected)

    def test_support_handoff_persists_linked_case_and_conversation_to_disk(self):
        import json
        import tempfile
        from pathlib import Path

        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"]
        )

        original_id = conversation["conversation_id"]

        diagnostic_answers = {
            "affected_devices": "one",
            "2.4GHz_home_wifi": "yes",
            "customer_reported_cloud_status": "Connected / Online",
        }

        for question, answer in diagnostic_answers.items():
            smartassist_main.record_question_asked(
                conversation,
                question
            )

            smartassist_main.record_answer(
                conversation,
                question,
                answer,
                "customer",
                smartassist_main.sanitize_support_answer
            )

        actual_save_conversation = smartassist_main.save_conversation
        actual_load_conversation = smartassist_main.load_conversation
        actual_save_support_case = smartassist_main.save_support_case

        with tempfile.TemporaryDirectory() as directory:
            conversation_dir = Path(directory) / "conversations"
            support_case_dir = Path(directory) / "support_cases"
            conversation_dir.mkdir(parents=True, exist_ok=True)

            def save_to_test_directory(data, sanitizer):
                return actual_save_conversation(
                    data,
                    sanitizer,
                    conversation_dir
                )

            def save_case_to_test_directory(summary):
                return actual_save_support_case(
                    summary,
                    support_case_dir
                )

            with patch(
                "builtins.input",
                side_effect=["None", "2"]
            ), patch.object(
                smartassist_main,
                "save_conversation",
                side_effect=save_to_test_directory
            ), patch.object(
                smartassist_main,
                "save_support_case",
                side_effect=save_case_to_test_directory
            ), redirect_stdout(StringIO()) as output:

                summary = smartassist_main.run_support_handoff(
                    "Sternet Smart app control / disabled device card",
                    diagnostic_answers,
                    "Approved recovery workflow.",
                    conversation=conversation
                )

            self.assertIsNotNone(summary)

            # Verify the actual support-case JSON file.
            case_path = (
                support_case_dir
                / f"{summary['case_id']}.json"
            )

            self.assertTrue(case_path.is_file())

            with case_path.open("r", encoding="utf-8") as file:
                saved_case = json.load(file)

            # Reload the actual conversation JSON file.
            loaded_conversation = actual_load_conversation(
                original_id,
                conversation_dir
            )

        # Both records must reference the same case.
        self.assertEqual(
            saved_case["case_id"],
            summary["case_id"]
        )

        self.assertEqual(
            loaded_conversation["case_id"],
            saved_case["case_id"]
        )

        # Both records must preserve diagnostic answers.
        self.assertEqual(
            saved_case["diagnostic_answers"],
            diagnostic_answers
        )

        self.assertEqual(
            loaded_conversation["known_facts"],
            diagnostic_answers
        )

        # Verify final lifecycle state.
        self.assertEqual(
            loaded_conversation["conversation_id"],
            original_id
        )

        self.assertEqual(
            loaded_conversation["status"],
            "handed_off"
        )

        self.assertEqual(
            saved_case["resolution_status"],
            "unresolved"
        )

        self.assertTrue(
            saved_case["support_follow_up_required"]
        )

        self.assertEqual(
            len(loaded_conversation["diagnostic_events"]),
            3
        )

        self.assertIn(
            "Support case saved successfully:",
            output.getvalue()
        )

        self.assertIn(
            "Conversation saved successfully:",
            output.getvalue()
        )

    def test_failed_conversation_link_preserves_pending_support_case(self):
        import json
        import tempfile
        from pathlib import Path

        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"]
        )

        diagnostic_answers = {
            "affected_devices": "one",
            "2.4GHz_home_wifi": "yes",
        }

        actual_save_support_case = smartassist_main.save_support_case

        with tempfile.TemporaryDirectory() as directory:
            support_dir = Path(directory) / "support_cases"

            def save_to_test_directory(summary):
                return actual_save_support_case(
                    summary,
                    support_dir
                )

            with patch(
                "builtins.input",
                side_effect=["None", "2"]
            ), patch.object(
                smartassist_main,
                "save_support_case",
                side_effect=save_to_test_directory
            ), patch.object(
                smartassist_main,
                "persist_conversation_with_support_case",
                side_effect=OSError("Simulated conversation-save failure")
            ), redirect_stdout(StringIO()) as output:

                summary = smartassist_main.run_support_handoff(
                    "Sternet Smart app control",
                    diagnostic_answers,
                    "Approved recovery workflow.",
                    conversation=conversation
                )

            case_path = (
                support_dir / f"{summary['case_id']}.json"
            )

            self.assertTrue(case_path.is_file())

            with case_path.open(encoding="utf-8") as file:
                saved_case = json.load(file)

        self.assertEqual(
            saved_case["case_id"],
            summary["case_id"]
        )

        self.assertEqual(
            saved_case["conversation_id"],
            conversation["conversation_id"]
        )

        self.assertEqual(
            saved_case["linkage_status"],
            "pending"
        )

        self.assertIn(
            "conversation state could not be saved",
            output.getvalue().lower()
        )

    def test_linkage_failure_reports_conversation_already_saved(self):
        import tempfile
        from pathlib import Path

        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"]
        )

        actual_save_conversation = smartassist_main.save_conversation
        actual_save_support_case = smartassist_main.save_support_case
        actual_load_conversation = smartassist_main.load_conversation
        actual_load_support_case = smartassist_main.load_support_case

        diagnostic_answers = {
            "affected_devices": "one",
            "2.4GHz_home_wifi": "yes",
        }

        with tempfile.TemporaryDirectory() as directory:
            conversation_dir = Path(directory) / "conversations"
            support_dir = Path(directory) / "support_cases"

            conversation_dir.mkdir(parents=True)

            def save_conversation_to_test_directory(data, sanitizer):
                return actual_save_conversation(
                    data, sanitizer, conversation_dir
                )

            def save_case_to_test_directory(summary):
                return actual_save_support_case(summary, support_dir)

            with patch(
                "builtins.input",
                side_effect=["None", "2"]
            ), patch.object(
                smartassist_main,
                "save_conversation",
                side_effect=save_conversation_to_test_directory
            ), patch.object(
                smartassist_main,
                "save_support_case",
                side_effect=save_case_to_test_directory
            ), patch.object(
                smartassist_main,
                "mark_support_case_linked",
                side_effect=OSError("Simulated linkage failure")
            ), redirect_stdout(StringIO()) as output:

                summary = smartassist_main.run_support_handoff(
                    "Sternet Smart app control",
                    diagnostic_answers,
                    "Approved recovery workflow.",
                    conversation=conversation
                )

            saved_conversation = actual_load_conversation(
                conversation["conversation_id"],
                conversation_dir
            )

            saved_case = actual_load_support_case(
                summary["case_id"],
                support_dir
            )

        self.assertEqual(
            saved_conversation["case_id"],
            summary["case_id"]
        )

        self.assertEqual(
            saved_conversation["status"],
            "handed_off"
        )

        self.assertEqual(
            saved_case["linkage_status"],
            "pending"
        )

        self.assertIn(
            "conversation was saved, but support-case linkage",
            output.getvalue().lower()
        )

    def test_resume_routes_all_supported_diagnostic_workflows(self):
        scenarios = [
            ("app_control", "run_app_control_diagnostic", ()),
            ("cloud_remote_control", "run_remote_control_diagnostic", ()),
            ("alexa_voice_control", "run_voice_diagnostic", ("alexa",)),
            ("google_home_voice_control", "run_voice_diagnostic", ("google home",)),
            ("pairing_setup", "run_pairing_diagnostic", ()),
        ]

        for intent, function_name, extra_args in scenarios:
            with self.subTest(intent=intent):
                conversation = create_conversation(
                    intent=intent,
                    matched_channels=[intent]
                )

                conversation_id = conversation["conversation_id"]

                with patch(
                    "builtins.input",
                    return_value=conversation_id
                ), patch.object(
                    smartassist_main,
                    "load_conversation",
                    return_value=conversation
                ) as load_mock, patch.object(
                    smartassist_main,
                    function_name
                ) as diagnostic_mock, redirect_stdout(StringIO()):

                    smartassist_main.resume_existing_conversation()

                load_mock.assert_called_once_with(conversation_id)

                diagnostic_mock.assert_called_once_with(
                    *extra_args,
                    conversation
                )
    def test_app_control_resumes_from_real_disk_persistence(self):
        import tempfile

        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"]
        )

        original_id = conversation["conversation_id"]

        previous_answers = [
            ("affected_devices", "one"),
            ("2.4GHz_home_wifi", "yes"),
        ]

        for question, answer in previous_answers:
            smartassist_main.record_question_asked(
                conversation,
                question
            )

            smartassist_main.record_answer(
                conversation,
                question,
                answer,
                "customer",
                smartassist_main.sanitize_support_answer
            )

        # Keep references to the actual persistence functions.
        actual_save = smartassist_main.save_conversation
        actual_load = smartassist_main.load_conversation

        with tempfile.TemporaryDirectory() as directory:

            # Save the original conversation to a real JSON file.
            actual_save(
                conversation,
                smartassist_main.sanitize_support_answer,
                directory
            )

            def save_to_test_directory(data, sanitizer):
                return actual_save(data, sanitizer, directory)

            def load_from_test_directory(conversation_id):
                return actual_load(conversation_id, directory)

            # Resume through the actual application controller.
            with patch(
                "builtins.input",
                side_effect=[
                    original_id,
                    "2",
                    "None",
                    "2",
                ]
            ) as mocked_input, patch.object(
                smartassist_main,
                "save_conversation",
                side_effect=save_to_test_directory
            ), patch.object(
                smartassist_main,
                "load_conversation",
                side_effect=load_from_test_directory
            ), patch.object(
                smartassist_main,
                "save_support_case",
                return_value="test-case.json"
            ), redirect_stdout(StringIO()) as output:

                smartassist_main.resume_existing_conversation()

            # Reload the final conversation from the actual JSON file.
            loaded = actual_load(original_id, directory)

        # Original conversation identity must survive interruption.
        self.assertEqual(
            loaded["conversation_id"],
            original_id
        )

        # Previously collected answers must remain unchanged.
        self.assertEqual(
            loaded["known_facts"]["affected_devices"],
            "one"
        )

        self.assertEqual(
            loaded["known_facts"]["2.4GHz_home_wifi"],
            "yes"
        )

        # Only cloud status should be collected after resumption.
        self.assertEqual(
            loaded["known_facts"]["customer_reported_cloud_status"],
            "Disconnected / Offline (Cloud Unreachable)"
        )

        # No duplicate diagnostic events.
        self.assertEqual(
            len(loaded["diagnostic_events"]),
            3
        )

        self.assertEqual(
            len(loaded["asked_questions"]),
            3
        )

        self.assertEqual(
            loaded["status"],
            "handed_off"
        )

        self.assertIsNotNone(loaded["case_id"])

        self.assertIn(
            "Conversation loaded successfully.",
            output.getvalue()
        )

        self.assertEqual(mocked_input.call_count, 4)
    def test_remote_control_resumes_from_real_disk_persistence(self):
        import tempfile

        conversation = create_conversation(
            intent="cloud_remote_control",
            matched_channels=["cloud_remote_control"]
        )

        original_id = conversation["conversation_id"]

        previous_answers = [
            ("in_home_control", "yes"),
            ("away_from_home_control", "no"),
        ]

        for question, answer in previous_answers:
            smartassist_main.record_question_asked(
                conversation,
                question
            )

            smartassist_main.record_answer(
                conversation,
                question,
                answer,
                "customer",
                smartassist_main.sanitize_support_answer
            )

        actual_save = smartassist_main.save_conversation
        actual_load = smartassist_main.load_conversation

        with tempfile.TemporaryDirectory() as directory:

            actual_save(
                conversation,
                smartassist_main.sanitize_support_answer,
                directory
            )

            def save_to_test_directory(data, sanitizer):
                return actual_save(data, sanitizer, directory)

            def load_from_test_directory(conversation_id):
                return actual_load(conversation_id, directory)

            with patch(
                "builtins.input",
                side_effect=[
                    original_id,
                    "2",
                    "None",
                    "2",
                ]
            ) as mocked_input, patch.object(
                smartassist_main,
                "save_conversation",
                side_effect=save_to_test_directory
            ), patch.object(
                smartassist_main,
                "load_conversation",
                side_effect=load_from_test_directory
            ), patch.object(
                smartassist_main,
                "save_support_case",
                return_value="test-case.json"
            ), redirect_stdout(StringIO()) as output:

                smartassist_main.resume_existing_conversation()

            loaded = actual_load(original_id, directory)

        self.assertEqual(
            loaded["conversation_id"],
            original_id
        )

        self.assertEqual(
            loaded["known_facts"]["in_home_control"],
            "yes"
        )

        self.assertEqual(
            loaded["known_facts"]["away_from_home_control"],
            "no"
        )

        self.assertEqual(
            loaded["known_facts"]["cloud_status"],
            "Disconnected / Offline (Cloud Unreachable)"
        )

        self.assertEqual(
            len(loaded["diagnostic_events"]),
            3
        )

        self.assertEqual(
            len(loaded["asked_questions"]),
            3
        )

        self.assertEqual(loaded["status"], "handed_off")
        self.assertIsNotNone(loaded["case_id"])

        self.assertIn(
            "Conversation loaded successfully.",
            output.getvalue()
        )

        self.assertEqual(mocked_input.call_count, 4)
    def test_alexa_resumes_from_real_disk_persistence(self):
        import tempfile

        conversation = create_conversation(
            intent="alexa_voice_control",
            matched_channels=["alexa_voice_control"]
        )

        original_id = conversation["conversation_id"]

        previous_answers = [
            ("app_control_works", "Yes"),
            ("account_type", "registered"),
        ]

        for question, answer in previous_answers:
            smartassist_main.record_question_asked(
                conversation,
                question
            )

            smartassist_main.record_answer(
                conversation,
                question,
                answer,
                "customer",
                smartassist_main.sanitize_support_answer
            )

        actual_save = smartassist_main.save_conversation
        actual_load = smartassist_main.load_conversation

        with tempfile.TemporaryDirectory() as directory:

            actual_save(
                conversation,
                smartassist_main.sanitize_support_answer,
                directory
            )

            def save_to_test_directory(data, sanitizer):
                return actual_save(data, sanitizer, directory)

            def load_from_test_directory(conversation_id):
                return actual_load(conversation_id, directory)

            with patch(
                "builtins.input",
                side_effect=[
                    original_id,
                    "2",
                    "None",
                    "2",
                ]
            ) as mocked_input, patch.object(
                smartassist_main,
                "save_conversation",
                side_effect=save_to_test_directory
            ), patch.object(
                smartassist_main,
                "load_conversation",
                side_effect=load_from_test_directory
            ), patch.object(
                smartassist_main,
                "save_support_case",
                return_value="test-case.json"
            ), redirect_stdout(StringIO()) as output:

                smartassist_main.resume_existing_conversation()

            loaded = actual_load(original_id, directory)

        self.assertEqual(
            loaded["conversation_id"],
            original_id
        )

        self.assertEqual(
            loaded["known_facts"]["app_control_works"],
            "Yes"
        )

        self.assertEqual(
            loaded["known_facts"]["account_type"],
            "registered"
        )

        self.assertEqual(
            loaded["known_facts"]["cloud_status"],
            "Disconnected / Offline (Cloud Unreachable)"
        )

        self.assertEqual(
            len(loaded["diagnostic_events"]),
            3
        )

        self.assertEqual(
            len(loaded["asked_questions"]),
            3
        )

        self.assertEqual(loaded["status"], "handed_off")
        self.assertIsNotNone(loaded["case_id"])

        self.assertIn(
            "Conversation loaded successfully.",
            output.getvalue()
        )

        self.assertEqual(mocked_input.call_count, 4)

    def test_google_home_resumes_from_real_disk_persistence(self):
        import tempfile

        conversation = create_conversation(
            intent="google_home_voice_control",
            matched_channels=["google_home_voice_control"]
        )

        original_id = conversation["conversation_id"]

        previous_answers = [
            ("app_control_works", "Yes"),
            ("account_type", "registered"),
        ]

        for question, answer in previous_answers:
            smartassist_main.record_question_asked(
                conversation,
                question
            )

            smartassist_main.record_answer(
                conversation,
                question,
                answer,
                "customer",
                smartassist_main.sanitize_support_answer
            )

        actual_save = smartassist_main.save_conversation
        actual_load = smartassist_main.load_conversation

        with tempfile.TemporaryDirectory() as directory:

            actual_save(
                conversation,
                smartassist_main.sanitize_support_answer,
                directory
            )

            def save_to_test_directory(data, sanitizer):
                return actual_save(data, sanitizer, directory)

            def load_from_test_directory(conversation_id):
                return actual_load(conversation_id, directory)

            with patch(
                "builtins.input",
                side_effect=[
                    original_id,
                    "2",
                    "None",
                    "2",
                ]
            ) as mocked_input, patch.object(
                smartassist_main,
                "save_conversation",
                side_effect=save_to_test_directory
            ), patch.object(
                smartassist_main,
                "load_conversation",
                side_effect=load_from_test_directory
            ), patch.object(
                smartassist_main,
                "save_support_case",
                return_value="test-case.json"
            ), redirect_stdout(StringIO()) as output:

                smartassist_main.resume_existing_conversation()

            loaded = actual_load(original_id, directory)

        self.assertEqual(
            loaded["conversation_id"],
            original_id
        )

        self.assertEqual(
            loaded["known_facts"]["app_control_works"],
            "Yes"
        )

        self.assertEqual(
            loaded["known_facts"]["account_type"],
            "registered"
        )

        self.assertEqual(
            loaded["known_facts"]["cloud_status"],
            "Disconnected / Offline (Cloud Unreachable)"
        )

        self.assertEqual(
            len(loaded["diagnostic_events"]),
            3
        )

        self.assertEqual(
            len(loaded["asked_questions"]),
            3
        )

        self.assertEqual(loaded["status"], "handed_off")
        self.assertIsNotNone(loaded["case_id"])

        self.assertIn(
            "Conversation loaded successfully.",
            output.getvalue()
        )

        self.assertIn(
            "Selected assistant: Google Home",
            output.getvalue()
        )

        self.assertEqual(mocked_input.call_count, 4)

    def test_pairing_resumes_from_real_disk_persistence(self):
        import tempfile

        conversation = create_conversation(
            intent="pairing_setup",
            matched_channels=["pairing_setup"]
        )

        original_id = conversation["conversation_id"]

        previous_answers = [
            ("2.4 GHz home Wi-Fi available", "yes"),
            ("Home Wi-Fi WPA/WPA2 security", "yes"),
            ("ST_Smart hotspot visible", "yes"),
        ]

        for question, answer in previous_answers:
            smartassist_main.record_question_asked(
                conversation,
                question
            )

            smartassist_main.record_answer(
                conversation,
                question,
                answer,
                "customer",
                smartassist_main.sanitize_support_answer
            )

        actual_save = smartassist_main.save_conversation
        actual_load = smartassist_main.load_conversation

        with tempfile.TemporaryDirectory() as directory:

            actual_save(
                conversation,
                smartassist_main.sanitize_support_answer,
                directory
            )

            def save_to_test_directory(data, sanitizer):
                return actual_save(data, sanitizer, directory)

            def load_from_test_directory(conversation_id):
                return actual_load(conversation_id, directory)

            with patch(
                "builtins.input",
                side_effect=[
                    original_id,
                    "1",
                    "None",
                    "2",
                ]
            ) as mocked_input, patch.object(
                smartassist_main,
                "save_conversation",
                side_effect=save_to_test_directory
            ), patch.object(
                smartassist_main,
                "load_conversation",
                side_effect=load_from_test_directory
            ), patch.object(
                smartassist_main,
                "save_support_case",
                return_value="test-case.json"
            ), redirect_stdout(StringIO()) as output:

                smartassist_main.resume_existing_conversation()

            loaded = actual_load(original_id, directory)

        self.assertEqual(
            loaded["conversation_id"],
            original_id
        )

        for question, answer in previous_answers:
            self.assertEqual(
                loaded["known_facts"][question],
                answer
            )

        self.assertEqual(
            loaded["known_facts"]["Phone connected to ST_Smart"],
            "yes"
        )

        self.assertEqual(
            len(loaded["diagnostic_events"]),
            4
        )

        self.assertEqual(
            len(loaded["asked_questions"]),
            4
        )

        self.assertEqual(loaded["status"], "handed_off")
        self.assertIsNotNone(loaded["case_id"])

        self.assertIn(
            "Conversation loaded successfully.",
            output.getvalue()
        )

        self.assertEqual(mocked_input.call_count, 4)

    def test_resume_rejects_invalid_conversation_id(self):
        with patch(
            "builtins.input",
            return_value="INVALID-ID"
        ), patch.object(
            smartassist_main,
            "load_conversation",
            side_effect=smartassist_main.ConversationStateError(
                "Invalid conversation ID."
            )
        ), redirect_stdout(StringIO()) as output:

            smartassist_main.resume_existing_conversation()

        self.assertIn(
            "Unable to load the saved conversation.",
            output.getvalue()
        )

    def test_resume_handles_missing_conversation_file(self):
        with patch(
            "builtins.input",
            return_value="CONV-000000000000"
        ), patch.object(
            smartassist_main,
            "load_conversation",
            side_effect=FileNotFoundError
        ), redirect_stdout(StringIO()) as output:

            smartassist_main.resume_existing_conversation()

        self.assertIn(
            "No saved conversation was found",
            output.getvalue()
        )

    def test_resume_rejects_closed_conversations(self):
        for status in ("completed", "handed_off"):
            with self.subTest(status=status):
                conversation = create_conversation(
                    intent="app_control",
                    matched_channels=["app_control"]
                )

                conversation["status"] = status

                with patch(
                    "builtins.input",
                    return_value=conversation["conversation_id"]
                ), patch.object(
                    smartassist_main,
                    "load_conversation",
                    return_value=conversation
                ), patch.object(
                    smartassist_main,
                    "run_app_control_diagnostic"
                ) as diagnostic_mock, redirect_stdout(StringIO()) as output:

                    smartassist_main.resume_existing_conversation()

                diagnostic_mock.assert_not_called()

                self.assertIn(
                    "This conversation cannot be resumed.",
                    output.getvalue()
                )

    def test_main_menu_resume_option_calls_resume_controller(self):
        with patch(
            "builtins.input",
            return_value="3"
        ), patch.object(
            smartassist_main,
            "resume_existing_conversation"
        ) as resume_mock, redirect_stdout(StringIO()):

            smartassist_main.main()

        resume_mock.assert_called_once()

    def test_live_answer_save_failure_restores_previous_conversation(self):
        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"],
            missing_information=["affected_devices"]
        )

        original_state = deepcopy(conversation)

        with patch.object(
            smartassist_main,
            "save_conversation",
            side_effect=OSError("Simulated disk failure")
        ):
            with self.assertRaises(
                smartassist_main.ConversationPersistenceError
            ):
                smartassist_main.record_live_conversation_answer(
                    conversation,
                    "affected_devices",
                    "one"
                )

        self.assertEqual(conversation, original_state)

        self.assertNotIn(
            "affected_devices",
            conversation["known_facts"]
        )

        self.assertEqual(
            conversation["diagnostic_events"],
            []
        )

    def test_live_question_save_failure_restores_previous_conversation(self):
        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"],
            missing_information=["affected_devices"]
        )

        original_state = deepcopy(conversation)

        with patch.object(
            smartassist_main,
            "save_conversation",
            side_effect=OSError("Simulated disk failure")
        ):
            with self.assertRaises(
                smartassist_main.ConversationPersistenceError
            ):
                smartassist_main.record_live_conversation_question(
                    conversation,
                    "affected_devices"
                )

        self.assertEqual(conversation, original_state)

        self.assertEqual(
            conversation["asked_questions"],
            []
        )

        self.assertEqual(
            conversation["missing_information"],
            ["affected_devices"]
        )

    def test_resume_handles_conversation_persistence_failure(self):
        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"]
        )

        with patch(
            "builtins.input",
            return_value=conversation["conversation_id"]
        ), patch.object(
            smartassist_main,
            "load_conversation",
            return_value=conversation
        ), patch.object(
            smartassist_main,
            "run_app_control_diagnostic",
            side_effect=smartassist_main.ConversationPersistenceError(
                "Simulated disk failure"
            )
        ), redirect_stdout(StringIO()) as output:

            smartassist_main.resume_existing_conversation()

        self.assertIn(
            "WARNING: Diagnostic paused.",
            output.getvalue()
        )

        self.assertIn(
            "The last successfully saved conversation is preserved.",
            output.getvalue()
        )

    def test_new_conversation_handles_persistence_failure(self):
        with patch(
            "builtins.input",
            side_effect=["2", "1"]
        ), patch.object(
            smartassist_main,
            "run_app_control_diagnostic",
            side_effect=smartassist_main.ConversationPersistenceError(
                "Simulated disk failure"
            )
        ), redirect_stdout(StringIO()) as output:

            smartassist_main.main()

        self.assertIn(
            "WARNING: Diagnostic paused.",
            output.getvalue()
        )

        self.assertIn(
            "Customer answer could not be saved.",
            output.getvalue()
        )

        self.assertIn(
            "The last successfully saved conversation is preserved.",
            output.getvalue()
        )

if __name__ == "__main__":
    unittest.main()
