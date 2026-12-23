
import unittest
from datetime import datetime

from conversation_state import (
    ConversationStateError,
    create_conversation,
    record_answer,
    record_question_asked,
    get_conversation_progress,
    transition_conversation_status,
)


class TestConversationCreation(unittest.TestCase):

    def test_creates_valid_conversation(self):
        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"],
            missing_information=["affected_devices", "device_model"],
        )

        self.assertTrue(
            conversation["conversation_id"].startswith("CONV-")
        )
        self.assertEqual(conversation["status"], "active")
        self.assertEqual(conversation["intent"], "app_control")
        self.assertEqual(conversation["known_facts"], {})
        self.assertEqual(
            conversation["missing_information"],
            ["affected_devices", "device_model"],
        )

    def test_rejects_invalid_intent(self):
        with self.assertRaises(ConversationStateError):
            create_conversation(intent="unknown_issue")

    def test_rejects_duplicate_channels(self):
        with self.assertRaises(ConversationStateError):
            create_conversation(
                intent="app_control",
                matched_channels=["app_control", "app_control"],
            )

    def test_generates_unique_conversation_ids(self):
        first = create_conversation()
        second = create_conversation()

        self.assertNotEqual(
            first["conversation_id"],
            second["conversation_id"],
        )

    def test_creates_utc_timestamps(self):
        conversation = create_conversation()

        timestamp = datetime.fromisoformat(
            conversation["created_at_utc"]
        )

        self.assertIsNotNone(timestamp.tzinfo)
        self.assertEqual(timestamp.utcoffset().total_seconds(), 0)


class TestAnswerMemory(unittest.TestCase):

    def setUp(self):
        self.conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"],
            missing_information=["affected_devices", "device_model"],
        )

    def test_records_customer_answer(self):
        record_answer(
            self.conversation,
            "affected_devices",
            "one",
            "customer",
            lambda question, answer: str(answer),
        )

        self.assertEqual(
            self.conversation["known_facts"]["affected_devices"],
            "one",
        )

    def test_removes_answered_information_from_missing_list(self):
        record_answer(
            self.conversation,
            "affected_devices",
            "one",
            "customer",
            lambda question, answer: str(answer),
        )

        self.assertEqual(
            self.conversation["missing_information"],
            ["device_model"],
        )

    def test_preserves_diagnostic_event(self):
        record_answer(
            self.conversation,
            "affected_devices",
            "one",
            "customer",
            lambda question, answer: str(answer),
        )

        event = self.conversation["diagnostic_events"][0]

        self.assertEqual(event["question_key"], "affected_devices")
        self.assertEqual(event["answer_value"], "one")
        self.assertEqual(event["answer_source"], "customer")
        self.assertIn("recorded_at_utc", event)

    def test_updates_answer_without_deleting_history(self):
        sanitizer = lambda question, answer: str(answer)

        record_answer(
            self.conversation,
            "affected_devices",
            "one",
            "customer",
            sanitizer,
        )

        record_answer(
            self.conversation,
            "affected_devices",
            "multiple",
            "customer",
            sanitizer,
        )

        self.assertEqual(
            self.conversation["known_facts"]["affected_devices"],
            "multiple",
        )

        self.assertEqual(
            len(self.conversation["diagnostic_events"]),
            2,
        )

    def test_rejects_invalid_answer_source(self):
        with self.assertRaises(ConversationStateError):
            record_answer(
                self.conversation,
                "affected_devices",
                "one",
                "unknown_source",
                lambda question, answer: str(answer),
            )

    def test_rejects_answer_in_inactive_conversation(self):
        self.conversation["status"] = "completed"

        with self.assertRaises(ConversationStateError):
            record_answer(
                self.conversation,
                "affected_devices",
                "one",
                "customer",
                lambda question, answer: str(answer),
            )


class TestQuestionTracking(unittest.TestCase):

    def setUp(self):
        self.conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"],
        )

    def test_records_question_once(self):
        first = record_question_asked(
            self.conversation,
            "affected_devices",
        )

        second = record_question_asked(
            self.conversation,
            "affected_devices",
        )

        self.assertTrue(first)
        self.assertFalse(second)

        self.assertEqual(
            self.conversation["asked_questions"],
            ["affected_devices"],
        )

    def test_asked_question_is_added_to_missing_information(self):
        record_question_asked(
            self.conversation,
            "affected_devices",
        )

        self.assertEqual(
            self.conversation["missing_information"],
            ["affected_devices"],
        )

        record_question_asked(
            self.conversation,
            "affected_devices",
        )

        self.assertEqual(
            self.conversation["missing_information"],
            ["affected_devices"],
        )

class TestConversationLifecycle(unittest.TestCase):

    def setUp(self):
        self.conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"],
        )

    def test_active_conversation_can_be_completed(self):
        transition_conversation_status(
            self.conversation,
            "completed"
        )

        self.assertEqual(
            self.conversation["status"],
            "completed"
        )

    def test_active_conversation_can_be_handed_off(self):
        transition_conversation_status(
            self.conversation,
            "handed_off"
        )

        self.assertEqual(
            self.conversation["status"],
            "handed_off"
        )

    def test_handed_off_conversation_can_be_completed(self):
        transition_conversation_status(
            self.conversation,
            "handed_off"
        )

        transition_conversation_status(
            self.conversation,
            "completed"
        )

        self.assertEqual(
            self.conversation["status"],
            "completed"
        )

    def test_completed_conversation_cannot_be_reopened(self):
        transition_conversation_status(
            self.conversation,
            "completed"
        )

        with self.assertRaises(ConversationStateError):
            transition_conversation_status(
                self.conversation,
                "active"
            )


class TestConversationProgress(unittest.TestCase):

    def setUp(self):
        self.conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"],
            missing_information=["affected_devices", "device_model"],
        )

    def test_initial_state_is_ready_for_question(self):
        result = get_conversation_progress(self.conversation)

        self.assertEqual(result["state"], "ready_for_question")
        self.assertEqual(result["next_question"], "affected_devices")

    def test_asked_question_waits_for_answer(self):
        record_question_asked(
            self.conversation,
            "affected_devices",
        )

        result = get_conversation_progress(self.conversation)

        self.assertEqual(result["state"], "awaiting_answer")
        self.assertEqual(
            result["pending_question"],
            "affected_devices",
        )

    def test_answered_question_moves_to_next_question(self):
        record_question_asked(
            self.conversation,
            "affected_devices",
        )

        record_answer(
            self.conversation,
            "affected_devices",
            "one",
            "customer",
            lambda question, answer: str(answer),
        )

        result = get_conversation_progress(self.conversation)

        self.assertEqual(result["state"], "ready_for_question")
        self.assertEqual(result["next_question"], "device_model")

    def test_all_answers_allow_diagnostic_progression(self):
        sanitizer = lambda question, answer: str(answer)

        for question, answer in [
            ("affected_devices", "one"),
            ("device_model", "Model-A"),
        ]:
            record_question_asked(self.conversation, question)

            record_answer(
                self.conversation,
                question,
                answer,
                "customer",
                sanitizer,
            )

        result = get_conversation_progress(self.conversation)

        self.assertEqual(
            result["state"],
            "ready_for_diagnostic",
        )



class TestConversationPersistence(unittest.TestCase):

    def setUp(self):
        from backend.conversation_state import create_conversation

        self.conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"],
            missing_information=["affected_devices"],
        )

    def test_save_and_load_conversation(self):
        import tempfile

        from backend.conversation_state import (
            save_conversation,
            load_conversation,
        )

        self.conversation["known_facts"]["affected_devices"] = "one"

        with tempfile.TemporaryDirectory() as directory:
            save_conversation(
                self.conversation,
                lambda question, answer: str(answer),
                directory,
            )

            loaded = load_conversation(
                self.conversation["conversation_id"],
                directory,
            )

        self.assertEqual(
            loaded["known_facts"]["affected_devices"],
            "one",
        )

    def test_save_sanitizes_sensitive_information(self):
        import tempfile

        from backend.conversation_state import (
            save_conversation,
            load_conversation,
        )

        self.conversation["known_facts"]["wifi_password"] = "secret123"

        self.conversation["diagnostic_events"].append({
            "question_key": "wifi_password",
            "answer_value": "secret123",
            "answer_source": "customer",
            "recorded_at_utc": self.conversation["created_at_utc"],
        })

        def sanitizer(question, answer):
            if "password" in question.lower():
                return "[REDACTED]"
            return str(answer)

        with tempfile.TemporaryDirectory() as directory:
            save_conversation(self.conversation, sanitizer, directory)

            loaded = load_conversation(
                self.conversation["conversation_id"],
                directory,
            )

        self.assertEqual(
            loaded["known_facts"]["wifi_password"],
            "[REDACTED]",
        )

        self.assertEqual(
            loaded["diagnostic_events"][0]["answer_value"],
            "[REDACTED]",
        )

    def test_saving_updates_existing_conversation(self):
        import tempfile

        from backend.conversation_state import (
            save_conversation,
            load_conversation,
        )

        with tempfile.TemporaryDirectory() as directory:

            save_conversation(
                self.conversation,
                lambda question, answer: str(answer),
                directory,
            )

            self.conversation["known_facts"]["affected_devices"] = "multiple"

            save_conversation(
                self.conversation,
                lambda question, answer: str(answer),
                directory,
            )

            loaded = load_conversation(
                self.conversation["conversation_id"],
                directory,
            )

        self.assertEqual(
            loaded["known_facts"]["affected_devices"],
            "multiple",
        )

    def test_save_rejects_invalid_conversation_id(self):
        import tempfile

        from backend.conversation_state import (
            save_conversation,
            ConversationStateError,
        )

        self.conversation["conversation_id"] = "../invalid"

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ConversationStateError):
                save_conversation(
                    self.conversation,
                    lambda question, answer: str(answer),
                    directory,
                )

    def test_load_rejects_invalid_conversation_id(self):

        from backend.conversation_state import (
            load_conversation,
            ConversationStateError,
        )

        with self.assertRaises(ConversationStateError):
            load_conversation("../invalid")

    def test_load_rejects_missing_conversation(self):
        import tempfile

        from backend.conversation_state import load_conversation

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                load_conversation(
                    self.conversation["conversation_id"],
                    directory,
                )

    def test_save_rejects_empty_sanitized_answer(self):
        import tempfile

        from backend.conversation_state import (
            save_conversation,
            ConversationStateError,
        )

        self.conversation["known_facts"]["affected_devices"] = "one"

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ConversationStateError):
                save_conversation(
                    self.conversation,
                    lambda question, answer: "",
                    directory,
                )

    def test_save_rejects_empty_sanitized_diagnostic_answer(self):
        import tempfile

        from backend.conversation_state import (
            save_conversation,
            ConversationStateError,
        )

        self.conversation["diagnostic_events"].append({
            "question_key": "affected_devices",
            "answer_value": "one",
            "answer_source": "customer",
            "recorded_at_utc": self.conversation["created_at_utc"],
        })

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ConversationStateError):
                save_conversation(
                    self.conversation,
                    lambda question, answer: "",
                    directory,
                )
    def test_save_rejects_invalid_diagnostic_answer_source(self):
        import tempfile

        from backend.conversation_state import (
            save_conversation,
            ConversationStateError,
        )

        self.conversation["diagnostic_events"].append({
            "question_key": "affected_devices",
            "answer_value": "one",
            "answer_source": "unknown_source",
            "recorded_at_utc": self.conversation["created_at_utc"],
        })

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ConversationStateError):
                save_conversation(
                    self.conversation,
                    lambda question, answer: str(answer),
                    directory,
                )

class TestConversationValidationHardening(unittest.TestCase):

    def test_rejects_composite_sensitive_field_names(self):
        sensitive_fields = [
            "wifi_password",
            "home_wifi_password",
            "otp_code",
        ]

        for field in sensitive_fields:
            with self.subTest(field=field):
                with self.assertRaises(ConversationStateError):
                    create_conversation(
                        missing_information=[field]
                    )

    def test_record_answer_normalizes_question_key(self):
        conversation = create_conversation(
            intent="app_control",
            matched_channels=["app_control"],
            missing_information=["affected_devices"],
        )

        record_answer(
            conversation,
            " affected_devices ",
            "one",
            "customer",
            lambda question, answer: str(answer),
        )

        self.assertEqual(
            conversation["known_facts"]["affected_devices"],
            "one",
        )

        self.assertEqual(
            conversation["missing_information"],
            [],
        )

    def test_rejects_non_string_answer_source(self):
        conversation = create_conversation()

        with self.assertRaises(ConversationStateError):
            record_answer(
                conversation,
                "affected_devices",
                "one",
                [],
                lambda question, answer: str(answer),
            )

if __name__ == "__main__":
    unittest.main()