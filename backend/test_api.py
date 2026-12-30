import hashlib
import unittest

from unittest.mock import patch
from fastapi.testclient import TestClient

import api


TEST_ACCESS_TOKEN = "smartassist-local-test-token"

TEST_ACCESS_TOKEN_HASH = hashlib.sha256(
    TEST_ACCESS_TOKEN.encode("utf-8")
).hexdigest()

TEST_AUTH_HEADERS = {
    "X-Conversation-Token": TEST_ACCESS_TOKEN,
}


def add_test_access_token(conversation):
    """Attach a test-only token hash to a conversation fixture."""

    conversation["access_token_hash"] = TEST_ACCESS_TOKEN_HASH
    return conversation


client = TestClient(
    api.app,
    headers=TEST_AUTH_HEADERS,
)


class TestSmartAssistAPI(unittest.TestCase):

    def setUp(self):
        """Reset rate limits before each isolated API test."""
        api.rate_limiter.reset()

    def test_health_endpoint(self):
        response = client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["status"],
            "ok"
        )
        self.assertEqual(
            response.json()["ai_provider"],
            "Google Gemini"
        )

    def test_start_conversation_returns_first_diagnostic_question(self):
        classification = {
            "intent": "app_control",
            "matched_channels": ["app_control"],
            "confidence": "high",
            "needs_clarification": False,
            "clarifying_question": "",
            "reason": "The customer reported an app-control issue."
        }

        with patch.object(
            api,
            "detect_critical_safety_issue",
            return_value=False
        ), patch.object(
            api,
            "classify_customer_message_gemini",
            return_value=classification
        ) as mock_gemini, patch.object(
            api,
            "record_live_conversation_question"
        ) as mock_record_question:

            response = client.post(
                "/api/v1/conversations",
                json={
                    "message": "My Sternet Smart app cannot control my light."
                }
            )

        self.assertEqual(response.status_code, 201)

        result = response.json()
        access_token = result["conversation_access_token"]

        self.assertTrue(access_token)

        saved_conversation = mock_record_question.call_args.args[0]

        expected_hash = hashlib.sha256(
            access_token.encode("utf-8")
        ).hexdigest()

        self.assertEqual(
            saved_conversation["access_token_hash"],
            expected_hash,
        )

        self.assertNotIn(
            "conversation_access_token",
            saved_conversation,
        )

        self.assertEqual(
            result["status"],
            "conversation_started"
        )

        self.assertTrue(
            result["conversation_id"].startswith("CONV-")
        )

        self.assertEqual(
            result["intent"],
            "app_control"
        )

        self.assertEqual(
            result["next_question"]["question_key"],
            "affected_devices"
        )

        self.assertTrue(
            result["next_question"]["question"]
        )

        self.assertEqual(
            len(result["next_question"]["options"]),
            2
        )

        mock_gemini.assert_called_once()
        mock_record_question.assert_called_once()

        recorded_call = mock_record_question.call_args

        self.assertEqual(
            recorded_call.args[1],
            "affected_devices"
        )

    def test_critical_safety_complaint_bypasses_gemini(self):
        customer_message = (
            "My smart light is producing sparks and a burning smell."
        )

        safety_summary = {
            "case_id": "SA-1234ABCD",
            "case_status": "Needs human support review",
            "mandatory_escalation": True,
            "support_follow_up_required": True,
            "recommended_next_action": (
                "Stop using the affected lighting product."
            ),
        }

        with patch.object(
            api,
            "detect_critical_safety_issue",
            return_value=True
        ) as safety_detector, patch.object(
            api,
            "build_critical_safety_support_summary",
            return_value=safety_summary
        ) as summary_builder, patch.object(
            api,
            "save_support_case"
        ) as save_case, patch.object(
            api,
            "classify_customer_message_gemini"
        ) as mock_gemini:

            response = client.post(
                "/api/v1/classify",
                json={"message": customer_message}
            )

        self.assertEqual(response.status_code, 200)

        result = response.json()

        self.assertEqual(
            result["status"],
            "critical_safety_escalation"
        )
        self.assertEqual(
            result["case_id"],
            "SA-1234ABCD"
        )
        self.assertTrue(result["mandatory_escalation"])
        self.assertTrue(result["support_follow_up_required"])
        self.assertTrue(result["case_saved"])

        safety_detector.assert_called_once_with(customer_message)
        summary_builder.assert_called_once_with(customer_message)
        save_case.assert_called_once_with(safety_summary)
        mock_gemini.assert_not_called()

    def test_classify_endpoint_returns_gemini_result(self):
        expected_result = {
            "intent": "app_control",
            "matched_channels": ["app_control"],
            "confidence": "high",
            "needs_clarification": False,
            "clarifying_question": "",
            "reason": "The customer reported an app control issue."
        }

        with patch.object(
            api,
            "classify_customer_message_gemini",
            return_value=expected_result
        ) as mock_classifier:

            response = client.post(
                "/api/v1/classify",
                json={
                    "message": "My smart light app cannot control my device."
                }
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), expected_result)

        mock_classifier.assert_called_once_with(
            "My smart light app cannot control my device."
        )

    def test_classify_handles_gemini_failure(self):
        with patch.object(
            api,
            "classify_customer_message_gemini",
            side_effect=api.IntentClassificationError(
                "Simulated Gemini failure"
            )
        ):
            response = client.post(
                "/api/v1/classify",
                json={"message": "Alexa is not working."}
            )

        self.assertEqual(response.status_code, 503)

    def test_empty_message_is_rejected(self):
        with patch.object(
            api,
            "classify_customer_message_gemini"
        ) as mock_classifier:

            response = client.post(
                "/api/v1/classify",
                json={"message": ""}
            )

        self.assertEqual(response.status_code, 422)
        mock_classifier.assert_not_called()

    def test_oversized_message_is_rejected(self):
        with patch.object(
            api,
            "classify_customer_message_gemini"
        ) as mock_classifier:

            response = client.post(
                "/api/v1/classify",
                json={"message": "A" * 1001}
            )

        self.assertEqual(response.status_code, 422)
        mock_classifier.assert_not_called()

    def test_unexpected_request_fields_are_rejected(self):
        with patch.object(
            api,
            "classify_customer_message_gemini"
        ) as mock_classifier:

            response = client.post(
                "/api/v1/classify",
                json={
                    "message": "My smart light is not responding.",
                    "technical_diagnosis": "device failure"
                }
            )

        self.assertEqual(response.status_code, 422)
        mock_classifier.assert_not_called()

    def test_critical_safety_escalation_reports_save_failure(self):
        safety_summary = {
            "case_id": "SA-1234ABCD",
            "case_status": "Needs human support review",
            "mandatory_escalation": True,
            "support_follow_up_required": True,
            "recommended_next_action": "Stop using the affected product."
        }

        with patch.object(
            api,
            "detect_critical_safety_issue",
            return_value=True
        ), patch.object(
            api,
            "build_critical_safety_support_summary",
            return_value=safety_summary
        ), patch.object(
            api,
            "save_support_case",
            side_effect=OSError("Simulated disk failure")
        ), patch.object(
            api,
            "classify_customer_message_gemini"
        ) as mock_gemini:

            response = client.post(
                "/api/v1/classify",
                json={
                    "message": "My light is producing sparks."
                }
            )

        self.assertEqual(response.status_code, 200)

        result = response.json()

        self.assertEqual(
            result["status"],
            "critical_safety_escalation"
        )

        self.assertFalse(result["case_saved"])
        self.assertTrue(result["mandatory_escalation"])
        self.assertTrue(result["support_follow_up_required"])

        mock_gemini.assert_not_called()

    def test_get_conversation_returns_saved_progress(self):
        from conversation_state import (
            create_conversation,
            record_question_asked,
        )

        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"],
        )
        add_test_access_token(conversation)

        record_question_asked(
            conversation,
            "affected_devices",
        )

        with patch.object(
            api,
            "load_conversation",
            return_value=conversation,
            create=True,
        ):
            response = client.get(
                f"/api/v1/conversations/{conversation['conversation_id']}"
            )

        self.assertEqual(response.status_code, 200)

        result = response.json()

        self.assertEqual(
            result["conversation_id"],
            conversation["conversation_id"],
        )

        self.assertEqual(result["intent"], "app_control")
        self.assertEqual(result["status"], "active")

        self.assertEqual(
            result["progress"]["state"],
            "awaiting_answer",
        )

        self.assertEqual(
            result["next_question"]["question_key"],
            "affected_devices",
        )

        self.assertEqual(
            len(result["next_question"]["options"]),
            2,
        )

    def test_submit_answer_returns_next_diagnostic_question(self):
        from conversation_state import (
            create_conversation,
            record_question_asked,
            record_answer,
        )

        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"],
        )
        add_test_access_token(conversation)

        record_question_asked(
            conversation,
            "affected_devices",
        )

        def record_answer_without_disk_save(
            saved_conversation,
            question_key,
            answer,
        ):
            record_answer(
                saved_conversation,
                question_key,
                answer,
                "customer",
                lambda question, value: str(value),
            )

        with patch.object(
            api,
            "load_conversation",
            return_value=conversation,
            create=True,
        ), patch.object(
            api,
            "record_live_conversation_answer",
            side_effect=record_answer_without_disk_save,
            create=True,
        ) as mock_record_answer, patch.object(
            api,
            "record_live_conversation_question"
        ) as mock_record_question:

            response = client.post(
                f"/api/v1/conversations/{conversation['conversation_id']}/answers",
                json={"answer": "one"},
            )

        self.assertEqual(response.status_code, 200)

        result = response.json()

        self.assertEqual(
            result["status"],
            "answer_recorded",
        )

        self.assertEqual(
            result["next_question"]["question_key"],
            "2.4GHz_home_wifi",
        )

        self.assertEqual(
            result["next_question"]["question"],
            "Is your device connected to the 2.4 GHz home Wi-Fi?",
        )

        self.assertEqual(
            conversation["known_facts"]["affected_devices"],
            "one",
        )

        mock_record_answer.assert_called_once()
        mock_record_question.assert_called_once()

    def test_complete_diagnostic_creates_and_links_support_case(self):
        conversation = {
            "conversation_id": "CONV-123456789ABC",
            "intent": "app_control",
            "status": "active",
            "access_token_hash": TEST_ACCESS_TOKEN_HASH,
            "known_facts": {},
        }

        diagnostic_result = {
            "issue_type": "Sternet Smart app control",
            "diagnostic_answers": {
                "affected_devices": "one",
                "2.4GHz_home_wifi": "yes",
            },
            "recommendation": "Check the app and device connection.",
        }

        summary = {
            "case_id": "SA-1234ABCD",
            "case_status": "Resolved",
            "resolution_status": "resolved",
            "support_follow_up_required": False,
        }

        case_path = "mock-support-case-path"

        with patch.object(
            api,
            "load_conversation",
            return_value=conversation,
        ), patch.object(
            api,
            "get_conversation_progress",
            return_value={
                "state": "ready_for_diagnostic",
                "pending_question": None,
                "next_question": None,
            },
        ), patch.object(
            api,
            "get_next_question_key",
            return_value=None,
        ), patch.object(
            api,
            "get_diagnostic_result",
            return_value=diagnostic_result,
        ) as mock_diagnostic, patch.object(
            api,
            "build_support_summary",
            return_value=summary,
        ) as mock_builder, patch.object(
            api,
            "save_support_case",
            return_value=case_path,
        ) as mock_save, patch.object(
            api,
            "persist_conversation_with_support_case",
        ) as mock_persist, patch.object(
            api,
            "mark_support_case_linked",
        ) as mock_link:

            response = client.post(
                "/api/v1/conversations/CONV-123456789ABC/complete",
                json={
                    "action_attempted": "Refreshed the app",
                    "resolution_status": "resolved",
                },
            )

        self.assertEqual(response.status_code, 201)

        result = response.json()

        self.assertEqual(
            result["status"],
            "diagnostic_completed",
        )
        self.assertEqual(
            result["case_id"],
            "SA-1234ABCD",
        )
        self.assertTrue(result["case_saved"])
        self.assertEqual(result["linkage_status"], "linked")
        self.assertEqual(result["conversation_status"], "completed")

        mock_diagnostic.assert_called_once()
        mock_builder.assert_called_once()
        mock_save.assert_called_once_with(summary)

        mock_persist.assert_called_once_with(
            conversation,
            diagnostic_result["diagnostic_answers"],
            "SA-1234ABCD",
            "completed",
        )

        mock_link.assert_called_once_with(
            "SA-1234ABCD",
            case_path,
        )

        self.assertEqual(
            summary["conversation_id"],
            "CONV-123456789ABC",
        )
        self.assertEqual(summary["linkage_status"], "pending")

    def test_complete_diagnostic_rejects_incomplete_conversation(self):
        conversation = {
            "conversation_id": "CONV-123456789ABC",
            "intent": "app_control",
            "status": "active",
            "access_token_hash": TEST_ACCESS_TOKEN_HASH,
            "known_facts": {},
        }

        with patch.object(
            api,
            "load_conversation",
            return_value=conversation,
        ), patch.object(
            api,
            "get_conversation_progress",
            return_value={
                "state": "awaiting_answer",
                "pending_question": "affected_devices",
                "next_question": None,
            },
        ), patch.object(
            api,
            "get_next_question_key",
            return_value="affected_devices",
        ), patch.object(
            api,
            "get_diagnostic_result",
        ) as mock_diagnostic, patch.object(
            api,
            "save_support_case",
        ) as mock_save:

            response = client.post(
                "/api/v1/conversations/CONV-123456789ABC/complete",
                json={
                    "action_attempted": "",
                    "resolution_status": "unresolved",
                },
            )

        self.assertEqual(response.status_code, 409)
        mock_diagnostic.assert_not_called()
        mock_save.assert_not_called()

    def test_complete_diagnostic_reports_pending_linkage_on_confirmation_failure(self):
        conversation = {
            "conversation_id": "CONV-123456789ABC",
            "intent": "app_control",
            "status": "active",
            "access_token_hash": TEST_ACCESS_TOKEN_HASH,
            "known_facts": {},
        }

        diagnostic_result = {
            "issue_type": "Sternet Smart app control",
            "diagnostic_answers": {},
            "recommendation": "Check the app connection.",
        }

        summary = {
            "case_id": "SA-1234ABCD",
            "case_status": "Needs human support review",
            "resolution_status": "unresolved",
            "support_follow_up_required": True,
        }

        with patch.object(
            api,
            "load_conversation",
            return_value=conversation,
        ), patch.object(
            api,
            "get_conversation_progress",
            return_value={
                "state": "ready_for_diagnostic",
                "pending_question": None,
                "next_question": None,
            },
        ), patch.object(
            api,
            "get_next_question_key",
            return_value=None,
        ), patch.object(
            api,
            "get_diagnostic_result",
            return_value=diagnostic_result,
        ), patch.object(
            api,
            "build_support_summary",
            return_value=summary,
        ), patch.object(
            api,
            "save_support_case",
            return_value="mock-support-case-path",
        ) as mock_save, patch.object(
            api,
            "persist_conversation_with_support_case",
        ) as mock_persist, patch.object(
            api,
            "mark_support_case_linked",
            side_effect=OSError(
                "Simulated linkage confirmation failure"
            ),
        ):

            with self.assertLogs(
                api.logger,
                level="ERROR",
            ) as log_context:

                response = client.post(
                    "/api/v1/conversations/CONV-123456789ABC/complete",
                    json={
                        "action_attempted": "Restarted the app",
                        "resolution_status": "unresolved",
                    },
                )

        self.assertEqual(response.status_code, 202)

        result = response.json()

        self.assertEqual(
            result["status"],
            "support_case_saved_linkage_pending",
        )
        self.assertTrue(result["case_saved"])
        self.assertEqual(result["linkage_status"], "pending")
        self.assertEqual(
            result["conversation_status"],
            "handed_off",
        )

        mock_save.assert_called_once()
        mock_persist.assert_called_once()

        self.assertTrue(
            any(
                "Support-case linkage confirmation failed" in message
                for message in log_context.output
            )
        )

        self.assertTrue(
            any(
                "error_type=OSError" in message
                for message in log_context.output
            )
        )

        self.assertNotIn(
            "Simulated linkage confirmation failure",
            str(log_context.output),
        )

    def test_complete_diagnostic_reports_support_case_save_failure(self):
        conversation = {
            "conversation_id": "CONV-123456789ABC",
            "intent": "app_control",
            "status": "active",
            "access_token_hash": TEST_ACCESS_TOKEN_HASH,
            "known_facts": {},
        }

        diagnostic_result = {
            "issue_type": "Sternet Smart app control",
            "diagnostic_answers": {},
            "recommendation": "Check the app connection.",
        }

        summary = {
            "case_id": "SA-1234ABCD",
            "case_status": "Needs human support review",
            "resolution_status": "unresolved",
            "support_follow_up_required": True,
        }

        with patch.object(
            api,
            "load_conversation",
            return_value=conversation,
        ), patch.object(
            api,
            "get_conversation_progress",
            return_value={
                "state": "ready_for_diagnostic",
                "pending_question": None,
                "next_question": None,
            },
        ), patch.object(
            api,
            "get_next_question_key",
            return_value=None,
        ), patch.object(
            api,
            "get_diagnostic_result",
            return_value=diagnostic_result,
        ), patch.object(
            api,
            "build_support_summary",
            return_value=summary,
        ), patch.object(
            api,
            "save_support_case",
            side_effect=OSError("Simulated disk failure"),
        ), patch.object(
            api,
            "persist_conversation_with_support_case",
        ) as mock_persist, patch.object(
            api,
            "mark_support_case_linked",
        ) as mock_link:

            response = client.post(
                "/api/v1/conversations/CONV-123456789ABC/complete",
                json={
                    "action_attempted": "",
                    "resolution_status": "unresolved",
                },
            )

        self.assertEqual(response.status_code, 503)
        mock_persist.assert_not_called()
        mock_link.assert_not_called()

    def test_complete_diagnostic_reports_pending_linkage_on_persistence_failure(self):
        conversation = {
            "conversation_id": "CONV-123456789ABC",
            "intent": "app_control",
            "status": "active",
            "access_token_hash": TEST_ACCESS_TOKEN_HASH,
            "known_facts": {},
        }

        diagnostic_result = {
            "issue_type": "Sternet Smart app control",
            "diagnostic_answers": {},
            "recommendation": "Check the app connection.",
        }

        summary = {
            "case_id": "SA-1234ABCD",
            "case_status": "Needs human support review",
            "resolution_status": "unresolved",
            "support_follow_up_required": True,
        }

        with patch.object(
            api,
            "load_conversation",
            return_value=conversation,
        ), patch.object(
            api,
            "get_conversation_progress",
            return_value={
                "state": "ready_for_diagnostic",
                "pending_question": None,
                "next_question": None,
            },
        ), patch.object(
            api,
            "get_next_question_key",
            return_value=None,
        ), patch.object(
            api,
            "get_diagnostic_result",
            return_value=diagnostic_result,
        ), patch.object(
            api,
            "build_support_summary",
            return_value=summary,
        ), patch.object(
            api,
            "save_support_case",
            return_value="mock-support-case-path",
        ), patch.object(
            api,
            "persist_conversation_with_support_case",
            side_effect=OSError("Simulated conversation save failure"),
        ), patch.object(
            api,
            "mark_support_case_linked",
        ) as mock_link:

            with self.assertLogs(
                api.logger,
                level="ERROR",
            ) as log_context:

                response = client.post(
                    "/api/v1/conversations/CONV-123456789ABC/complete",
                    json={
                        "action_attempted": "Restarted the app",
                        "resolution_status": "unresolved",
                    },
                )

        self.assertEqual(response.status_code, 202)

        result = response.json()

        self.assertEqual(
            result["status"],
            "support_case_saved_linkage_pending",
        )
        self.assertTrue(result["case_saved"])
        self.assertEqual(result["linkage_status"], "pending")
        self.assertTrue(
            any(
                "Conversation linkage persistence failed" in message
                for message in log_context.output
            )
        )

        self.assertTrue(
            any(
                "error_type=OSError" in message
                for message in log_context.output
            )
        )

        self.assertFalse(
            any(
                "Simulated conversation save failure" in message
                for message in log_context.output
            )
        )
        mock_link.assert_not_called()

    def test_submit_answer_recovers_unrecorded_next_question(self):
        conversation = {
            "conversation_id": "CONV-123456789ABC",
            "intent": "app_control",
            "status": "active",
            "access_token_hash": TEST_ACCESS_TOKEN_HASH,
            "known_facts": {
                "affected_devices": "one",
            },
        }

        with patch.object(
            api,
            "load_conversation",
            return_value=conversation,
        ), patch.object(
            api,
            "get_conversation_progress",
            return_value={
                "state": "ready_for_question",
                "pending_question": None,
                "next_question": "2.4GHz_home_wifi",
            },
        ), patch.object(
            api,
            "record_live_conversation_question",
        ) as mock_record_question, patch.object(
            api,
            "record_live_conversation_answer",
        ) as mock_record_answer, patch.object(
            api,
            "get_next_question_key",
            return_value="customer_reported_cloud_status",
        ):

            response = client.post(
                "/api/v1/conversations/CONV-123456789ABC/answers",
                json={
                    "question_key": "2.4GHz_home_wifi",
                    "answer": "yes",
                },
            )

        self.assertEqual(response.status_code, 200)

        result = response.json()

        self.assertEqual(
            result["status"],
            "answer_recorded",
        )
        self.assertEqual(
            result["answered_question"],
            "2.4GHz_home_wifi",
        )
        self.assertEqual(
            result["next_question"]["question_key"],
            "customer_reported_cloud_status",
        )

        self.assertEqual(
            mock_record_question.call_args_list[0].args[1],
            "2.4GHz_home_wifi",
        )
        mock_record_answer.assert_called_once_with(
            conversation,
            "2.4GHz_home_wifi",
            "yes",
        )
        self.assertEqual(mock_record_question.call_count, 2)

    def test_recovery_rejects_missing_question_key(self):
        conversation = {
            "conversation_id": "CONV-123456789ABC",
            "intent": "app_control",
            "status": "active",
            "access_token_hash": TEST_ACCESS_TOKEN_HASH,
            "known_facts": {
                "affected_devices": "one",
            },
        }

        with patch.object(
            api,
            "load_conversation",
            return_value=conversation,
        ), patch.object(
            api,
            "get_conversation_progress",
            return_value={
                "state": "ready_for_question",
                "pending_question": None,
                "next_question": "2.4GHz_home_wifi",
            },
        ), patch.object(
            api,
            "record_live_conversation_question",
        ) as mock_record_question, patch.object(
            api,
            "record_live_conversation_answer",
        ) as mock_record_answer:

            response = client.post(
                "/api/v1/conversations/CONV-123456789ABC/answers",
                json={"answer": "yes"},
            )

        self.assertEqual(response.status_code, 409)
        mock_record_question.assert_not_called()
        mock_record_answer.assert_not_called()

    def test_recovery_rejects_mismatched_question_key(self):
        conversation = {
            "conversation_id": "CONV-123456789ABC",
            "intent": "app_control",
            "status": "active",
            "access_token_hash": TEST_ACCESS_TOKEN_HASH,
            "known_facts": {
                "affected_devices": "one",
            },
        }

        with patch.object(
            api,
            "load_conversation",
            return_value=conversation,
        ), patch.object(
            api,
            "get_conversation_progress",
            return_value={
                "state": "ready_for_question",
                "pending_question": None,
                "next_question": "2.4GHz_home_wifi",
            },
        ), patch.object(
            api,
            "record_live_conversation_question",
        ) as mock_record_question, patch.object(
            api,
            "record_live_conversation_answer",
        ) as mock_record_answer:

            response = client.post(
                "/api/v1/conversations/CONV-123456789ABC/answers",
                json={
                    "question_key": "affected_devices",
                    "answer": "yes",
                },
            )

        self.assertEqual(response.status_code, 409)
        mock_record_question.assert_not_called()
        mock_record_answer.assert_not_called()

    def test_recovery_does_not_save_answer_if_question_persistence_fails(self):
        conversation = {
            "conversation_id": "CONV-123456789ABC",
            "intent": "app_control",
            "status": "active",
            "access_token_hash": TEST_ACCESS_TOKEN_HASH,
            "known_facts": {
                "affected_devices": "one",
            },
        }

        with patch.object(
            api,
            "load_conversation",
            return_value=conversation,
        ), patch.object(
            api,
            "get_conversation_progress",
            return_value={
                "state": "ready_for_question",
                "pending_question": None,
                "next_question": "2.4GHz_home_wifi",
            },
        ), patch.object(
            api,
            "record_live_conversation_question",
            side_effect=api.ConversationPersistenceError(
                "Simulated persistence failure"
            ),
        ) as mock_record_question, patch.object(
            api,
            "record_live_conversation_answer",
        ) as mock_record_answer:

            response = client.post(
                "/api/v1/conversations/CONV-123456789ABC/answers",
                json={
                    "question_key": "2.4GHz_home_wifi",
                    "answer": "yes",
                },
            )

        self.assertEqual(response.status_code, 503)
        mock_record_question.assert_called_once()
        mock_record_answer.assert_not_called()

    def test_recovery_handles_real_ready_for_diagnostic_state(self):
        from conversation_state import (
            create_conversation,
            record_question_asked,
            record_answer,
            get_conversation_progress,
        )

        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"],
        )
        add_test_access_token(conversation)

        record_question_asked(conversation, "affected_devices")

        record_answer(
            conversation,
            "affected_devices",
            "one",
            "customer",
            lambda question, answer: str(answer),
        )

        # Reproduce the actual state after the next-question save fails.
        progress = get_conversation_progress(conversation)

        self.assertEqual(
            progress["state"],
            "ready_for_diagnostic",
        )

        with patch.object(
            api,
            "load_conversation",
            return_value=conversation,
        ), patch(
            "main.save_conversation"
        ):

            response = client.post(
                f"/api/v1/conversations/{conversation['conversation_id']}/answers",
                json={
                    "question_key": "2.4GHz_home_wifi",
                    "answer": "yes",
                },
            )

        self.assertEqual(response.status_code, 200)

        result = response.json()

        self.assertEqual(
            result["answered_question"],
            "2.4GHz_home_wifi",
        )
        self.assertEqual(
            result["next_question"]["question_key"],
            "customer_reported_cloud_status",
        )
        self.assertEqual(
            conversation["known_facts"]["2.4GHz_home_wifi"],
            "yes",
        )

    def test_real_state_recovery_does_not_save_answer_if_question_save_fails(self):
        from conversation_state import (
            create_conversation,
            record_question_asked,
            record_answer,
            get_conversation_progress,
        )

        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"],
        )
        add_test_access_token(conversation)

        record_question_asked(conversation, "affected_devices")

        record_answer(
            conversation,
            "affected_devices",
            "one",
            "customer",
            lambda question, answer: str(answer),
        )

        progress = get_conversation_progress(conversation)

        self.assertEqual(
            progress["state"],
            "ready_for_diagnostic",
        )

        with patch.object(
            api,
            "load_conversation",
            return_value=conversation,
        ), patch.object(
            api,
            "record_live_conversation_question",
            side_effect=api.ConversationPersistenceError(
                "Simulated recovery save failure"
            ),
        ), patch.object(
            api,
            "record_live_conversation_answer",
        ) as mock_record_answer:

            response = client.post(
                f"/api/v1/conversations/{conversation['conversation_id']}/answers",
                json={
                    "question_key": "2.4GHz_home_wifi",
                    "answer": "yes",
                },
            )

        self.assertEqual(response.status_code, 503)
        mock_record_answer.assert_not_called()

    def test_missing_token_rejected_for_all_protected_routes(self):
        unauthenticated_client = TestClient(api.app)

        conversation = {
            "conversation_id": "CONV-123456789ABC",
            "intent": "app_control",
            "status": "active",
            "access_token_hash": TEST_ACCESS_TOKEN_HASH,
            "known_facts": {},
        }

        with patch.object(
            api,
            "load_conversation",
            return_value=conversation,
        ):
            responses = [
                unauthenticated_client.get(
                    "/api/v1/conversations/CONV-123456789ABC"
                ),
                unauthenticated_client.post(
                    "/api/v1/conversations/CONV-123456789ABC/answers",
                    json={"answer": "one"},
                ),
                unauthenticated_client.post(
                    "/api/v1/conversations/CONV-123456789ABC/complete",
                    json={"resolution_status": "unresolved"},
                ),
            ]

        for response in responses:
            self.assertEqual(response.status_code, 401)

    def test_invalid_token_rejected_for_all_protected_routes(self):
        unauthenticated_client = TestClient(api.app)

        conversation = {
            "conversation_id": "CONV-123456789ABC",
            "intent": "app_control",
            "status": "active",
            "access_token_hash": TEST_ACCESS_TOKEN_HASH,
            "known_facts": {},
        }

        invalid_headers = {
            "X-Conversation-Token": "incorrect-token",
        }

        with patch.object(
            api,
            "load_conversation",
            return_value=conversation,
        ):
            responses = [
                unauthenticated_client.get(
                    "/api/v1/conversations/CONV-123456789ABC",
                    headers=invalid_headers,
                ),
                unauthenticated_client.post(
                    "/api/v1/conversations/CONV-123456789ABC/answers",
                    json={"answer": "one"},
                    headers=invalid_headers,
                ),
                unauthenticated_client.post(
                    "/api/v1/conversations/CONV-123456789ABC/complete",
                    json={"resolution_status": "unresolved"},
                    headers=invalid_headers,
                ),
            ]

        for response in responses:
            self.assertEqual(response.status_code, 401)

    def test_gemini_rate_limit_returns_429_after_ten_requests(self):
        for _ in range(10):
            response = client.post(
                "/api/v1/conversations",
                json={},
            )
            self.assertEqual(response.status_code, 422)

        response = client.post(
            "/api/v1/conversations",
            json={},
        )

        self.assertEqual(response.status_code, 429)
        self.assertIn("Retry-After", response.headers)

    def test_conversation_rate_limit_returns_429_after_sixty_requests(self):
        url = (
            "/api/v1/conversations/"
            "CONV-123456789ABC"
        )

        for _ in range(60):
            response = client.get(url)
            self.assertNotEqual(response.status_code, 429)

        response = client.get(url)

        self.assertEqual(response.status_code, 429)
        self.assertIn("Retry-After", response.headers)

    def test_health_endpoint_is_exempt_from_rate_limiting(self):
        for _ in range(70):
            response = client.get("/health")
            self.assertEqual(response.status_code, 200)

    def test_gemini_and_conversation_limits_are_independent(self):
        for _ in range(10):
            response = client.post(
                "/api/v1/conversations",
                json={},
            )
            self.assertEqual(response.status_code, 422)

        response = client.get(
            "/api/v1/conversations/CONV-123456789ABC"
        )

        self.assertNotEqual(response.status_code, 429)

if __name__ == "__main__":
    unittest.main()