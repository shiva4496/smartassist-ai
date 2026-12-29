from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from classification_contract import MAX_MESSAGE_LENGTH

from gemini_intent_classifier import (
    classify_customer_message_gemini,
    IntentClassificationError,
)

from conversation_state import (
    create_conversation,
    load_conversation,
    get_conversation_progress,
    ConversationStateError,
)

from api_diagnostics import (
    get_next_question_key,
    get_question_definition,
    get_diagnostic_result,
)

from main import (
    detect_critical_safety_issue,
    build_critical_safety_support_summary,
    build_support_summary,
    save_support_case,
    persist_conversation_with_support_case,
    mark_support_case_linked,
    record_live_conversation_question,
    record_live_conversation_answer,
    ConversationPersistenceError,
)


app = FastAPI(
    title="SmartAssist AI API",
    description="Gemini-powered smart lighting customer support API.",
    version="1.0.0",
)


class ClassifyRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    message: str = Field(
        min_length=1,
        max_length=MAX_MESSAGE_LENGTH,
        description="Customer's smart lighting complaint.",
    )

class DiagnosticAnswerRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    question_key: str | None = Field(
        default=None,
        min_length=1,
        max_length=128,
        description="Question being answered, required during recovery.",
    )

    answer: str = Field(
        min_length=1,
        max_length=128,
        description="Answer to the currently pending diagnostic question.",
    )

class DiagnosticCompletionRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    action_attempted: str | None = Field(
        default=None,
        max_length=500,
        description="Action the customer attempted, if any.",
    )

    resolution_status: Literal[
        "resolved",
        "unresolved",
        "unsure",
    ] = Field(
        description="Whether the customer's issue has been resolved.",
    )


@app.get("/health")
def health_check():
    """Check whether the SmartAssist API is running."""

    return {
        "status": "ok",
        "service": "SmartAssist AI",
        "ai_provider": "Google Gemini",
    }


@app.post("/api/v1/classify")
def classify_customer_issue(request: ClassifyRequest):
    """Classify complaints using a safety-first Gemini workflow."""

    # Safety detection MUST happen before Gemini classification.
    if detect_critical_safety_issue(request.message):

        summary = build_critical_safety_support_summary(
            request.message
        )

        case_saved = True

        try:
            save_support_case(summary)
        except OSError:
            case_saved = False

        return {
            "status": "critical_safety_escalation",
            "case_id": summary["case_id"],
            "case_status": summary["case_status"],
            "mandatory_escalation": summary["mandatory_escalation"],
            "support_follow_up_required": (
                summary["support_follow_up_required"]
            ),
            "recommended_next_action": (
                summary["recommended_next_action"]
            ),
            "case_saved": case_saved,
            "message": (
                "Critical electrical safety concern detected. "
                "Normal troubleshooting has been stopped."
            ),
        }

    try:
        result = classify_customer_message_gemini(
            request.message
        )

        return result

    except IntentClassificationError:
        raise HTTPException(
            status_code=503,
            detail="Gemini classification is temporarily unavailable. Please retry.",
        )

@app.post("/api/v1/conversations", status_code=201)
def start_conversation(request: ClassifyRequest):
    """Start a persistent customer-support conversation."""

    # Always check electrical safety before Gemini.
    if detect_critical_safety_issue(request.message):
        summary = build_critical_safety_support_summary(
            request.message
        )

        case_saved = True

        try:
            save_support_case(summary)
        except OSError:
            case_saved = False

        return JSONResponse(
            status_code=200,
            content={
                "status": "critical_safety_escalation",
                "case_id": summary["case_id"],
                "case_status": summary["case_status"],
                "mandatory_escalation": True,
                "support_follow_up_required": True,
                "recommended_next_action": (
                    summary["recommended_next_action"]
                ),
                "case_saved": case_saved,
            },
        )

    # Classify using Google Gemini.
    try:
        classification = classify_customer_message_gemini(
            request.message
        )
    except IntentClassificationError:
        raise HTTPException(
            status_code=503,
            detail="Gemini classification is temporarily unavailable.",
        )

    # Do not start a diagnostic conversation for an unclear complaint.
    if classification["needs_clarification"]:
        return {
            "status": "clarification_required",
            "intent": classification["intent"],
            "matched_channels": classification["matched_channels"],
            "confidence": classification["confidence"],
            "clarifying_question": (
                classification["clarifying_question"]
            ),
        }

    # Create persistent conversation without storing raw complaint text.
    conversation = create_conversation(
        intent=classification["intent"],
        matched_channels=classification["matched_channels"],
    )

    # Select the first question using existing diagnostic branches.
    question_key = get_next_question_key(
        conversation["intent"],
        conversation["known_facts"],
    )

    if question_key is None:
        raise HTTPException(
            status_code=500,
            detail="No initial diagnostic question is available.",
        )

    try:
        record_live_conversation_question(
            conversation,
            question_key,
        )
    except ConversationPersistenceError:
        raise HTTPException(
            status_code=503,
            detail="Conversation could not be saved. Please retry.",
        )

    return {
        "status": "conversation_started",
        "conversation_id": conversation["conversation_id"],
        "intent": conversation["intent"],
        "matched_channels": conversation["matched_channels"],
        "confidence": classification["confidence"],
        "next_question": get_question_definition(question_key),
    }

@app.get("/api/v1/conversations/{conversation_id}")
def get_saved_conversation(conversation_id: str):
    """Retrieve a saved conversation and its diagnostic progress."""

    import re

    if not re.fullmatch(r"CONV-[A-F0-9]{12}", conversation_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid conversation ID.",
        )

    try:
        conversation = load_conversation(conversation_id)

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    except ConversationStateError:
        raise HTTPException(
            status_code=500,
            detail="Saved conversation could not be read.",
        )

    if conversation["status"] == "active":

        try:
            progress = get_conversation_progress(conversation)

        except ConversationStateError:
            raise HTTPException(
                status_code=500,
                detail="Conversation progress could not be determined.",
            )

        question_key = (
            progress["pending_question"]
            or progress["next_question"]
        )

    else:
        progress = {
            "state": conversation["status"],
            "pending_question": None,
            "next_question": None,
        }

        question_key = None

    next_question = (
        get_question_definition(question_key)
        if question_key is not None
        else None
    )

    return {
        "conversation_id": conversation["conversation_id"],
        "intent": conversation["intent"],
        "matched_channels": conversation["matched_channels"],
        "status": conversation["status"],
        "progress": progress,
        "next_question": next_question,
    }

@app.post(
    "/api/v1/conversations/{conversation_id}/answers"
)
def submit_diagnostic_answer(
    conversation_id: str,
    request: DiagnosticAnswerRequest,
):
    """Save a validated answer and return the next diagnostic step."""

    import re

    if not re.fullmatch(r"CONV-[A-F0-9]{12}", conversation_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid conversation ID.",
        )

    try:
        conversation = load_conversation(conversation_id)

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    except ConversationStateError:
        raise HTTPException(
            status_code=500,
            detail="Saved conversation could not be read.",
        )

    if conversation["status"] != "active":
        raise HTTPException(
            status_code=409,
            detail="This conversation is no longer active.",
        )

    try:
        progress = get_conversation_progress(conversation)

    except ConversationStateError:
        raise HTTPException(
            status_code=500,
            detail="Conversation progress is invalid.",
        )

    recovery_required = False

    if progress["state"] == "awaiting_answer":
        question_key = progress["pending_question"]

        if (
            request.question_key is not None
            and request.question_key != question_key
        ):
            raise HTTPException(
                status_code=409,
                detail="Question key does not match the pending question.",
            )

    elif progress["state"] == "ready_for_question":
        question_key = progress["next_question"]

        if (
            not question_key
            or request.question_key != question_key
        ):
            raise HTTPException(
                status_code=409,
                detail=(
                    "Provide the matching question_key to recover "
                    "the next diagnostic question."
                ),
            )

        recovery_required = True

    elif progress["state"] == "ready_for_diagnostic":
        # The previous answer may have been saved while the next
        # question failed to persist. Recheck the diagnostic engine.
        try:
            question_key = get_next_question_key(
                conversation["intent"],
                conversation["known_facts"],
            )

        except ValueError:
            raise HTTPException(
                status_code=500,
                detail="Next diagnostic question could not be determined.",
            )

        if question_key is None:
            raise HTTPException(
                status_code=409,
                detail="All diagnostic questions have already been answered.",
            )

        if request.question_key != question_key:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Provide the matching question_key to recover "
                    "the next diagnostic question."
                ),
            )

        recovery_required = True

    else:
        raise HTTPException(
            status_code=409,
            detail="No diagnostic question is available for an answer.",
        )

    try:
        question = get_question_definition(question_key)

    except ValueError:
        raise HTTPException(
            status_code=500,
            detail="Pending diagnostic question is invalid.",
        )

    allowed_answers = {
        option["value"]
        for option in question["options"]
    }

    if request.answer not in allowed_answers:
        raise HTTPException(
            status_code=422,
            detail="Answer is not valid for the pending diagnostic question.",
        )

    # Recover and persist a question that was not saved previously.
    if recovery_required:
        try:
            record_live_conversation_question(
                conversation,
                question_key,
            )

        except ConversationPersistenceError:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Recovered diagnostic question could not be saved. "
                    "Please retry."
                ),
            )

    # Save the answer using existing validation,
    # sanitization and rollback protection.
    try:
        record_live_conversation_answer(
            conversation,
            question_key,
            request.answer,
        )

    except ConversationPersistenceError:
        raise HTTPException(
            status_code=503,
            detail="Customer answer could not be saved. Please retry.",
        )

    # Select the next question using the existing diagnostic branches.
    try:
        next_question_key = get_next_question_key(
            conversation["intent"],
            conversation["known_facts"],
        )

        if next_question_key is None:
            return {
                "status": "ready_for_diagnostic",
                "conversation_id": conversation_id,
                "next_question": None,
                "progress": {
                    "state": "ready_for_diagnostic",
                    "pending_question": None,
                    "next_question": None,
                },
            }

        next_question = get_question_definition(
            next_question_key
        )

        record_live_conversation_question(
            conversation,
            next_question_key,
        )

    except ConversationPersistenceError:
        raise HTTPException(
            status_code=503,
            detail="Next diagnostic question could not be saved.",
        )

    except (ConversationStateError, ValueError):
        raise HTTPException(
            status_code=500,
            detail="Next diagnostic step could not be determined.",
        )

    return {
        "status": "answer_recorded",
        "conversation_id": conversation_id,
        "answered_question": question_key,
        "next_question": next_question,
        "progress": {
            "state": "awaiting_answer",
            "pending_question": next_question_key,
            "next_question": None,
        },
    }

@app.post(
    "/api/v1/conversations/{conversation_id}/complete",
    status_code=201,
)
def complete_diagnostic(
    conversation_id: str,
    request: DiagnosticCompletionRequest,
):
    """Generate a recommendation and create a linked support case."""

    import re

    if not re.fullmatch(r"CONV-[A-F0-9]{12}", conversation_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid conversation ID.",
        )

    try:
        conversation = load_conversation(conversation_id)

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    except ConversationStateError:
        raise HTTPException(
            status_code=500,
            detail="Saved conversation could not be read.",
        )

    if conversation["status"] != "active":
        raise HTTPException(
            status_code=409,
            detail="This conversation is no longer active.",
        )

    # Verify that all required diagnostic questions are complete.
    try:
        progress = get_conversation_progress(conversation)

        next_question_key = get_next_question_key(
            conversation["intent"],
            conversation["known_facts"],
        )

    except (ConversationStateError, ValueError):
        raise HTTPException(
            status_code=500,
            detail="Diagnostic progress could not be determined.",
        )

    if (
        progress["state"] != "ready_for_diagnostic"
        or next_question_key is not None
    ):
        raise HTTPException(
            status_code=409,
            detail="Complete all diagnostic questions before proceeding.",
        )

    # Generate the recommendation using the existing decision engine.
    try:
        diagnostic_result = get_diagnostic_result(
            conversation["intent"],
            conversation["known_facts"],
        )

    except (ValueError, KeyError):
        raise HTTPException(
            status_code=409,
            detail="Diagnostic information is incomplete or invalid.",
        )

    # Build a sanitized support-case summary.
    try:
        summary = build_support_summary(
            issue_type=diagnostic_result["issue_type"],
            diagnostic_answers=diagnostic_result["diagnostic_answers"],
            recommendation=diagnostic_result["recommendation"],
            action_attempted=request.action_attempted or "",
            resolution_status=request.resolution_status,
        )

    except (TypeError, ValueError):
        raise HTTPException(
            status_code=500,
            detail="Support-case summary could not be generated.",
        )

    # Save linkage information before persisting the support case.
    summary["conversation_id"] = conversation_id
    summary["linkage_status"] = "pending"

    try:
        case_path = save_support_case(summary)

    except OSError:
        raise HTTPException(
            status_code=503,
            detail="Support case could not be saved. Please retry.",
        )

    final_status = (
        "handed_off"
        if summary["support_follow_up_required"]
        else "completed"
    )

    # Persist the case link and conversation lifecycle.
    try:
        persist_conversation_with_support_case(
            conversation,
            diagnostic_result["diagnostic_answers"],
            summary["case_id"],
            final_status,
        )

    except Exception:
        return JSONResponse(
            status_code=202,
            content={
                "status": "support_case_saved_linkage_pending",
                "conversation_id": conversation_id,
                "case_id": summary["case_id"],
                "case_saved": True,
                "linkage_status": "pending",
                "message": (
                    "The support case was saved, but conversation "
                    "linkage is pending recovery."
                ),
            },
        )

    # Confirm the case-to-conversation link in the support-case record.
    try:
        mark_support_case_linked(
            summary["case_id"],
            case_path,
        )

    except Exception:
        return JSONResponse(
            status_code=202,
            content={
                "status": "support_case_saved_linkage_pending",
                "conversation_id": conversation_id,
                "case_id": summary["case_id"],
                "case_saved": True,
                "linkage_status": "pending",
                "conversation_status": final_status,
                "message": (
                    "The conversation was saved, but support-case "
                    "linkage confirmation is pending recovery."
                ),
            },
        )

    return {
        "status": "diagnostic_completed",
        "conversation_id": conversation_id,
        "case_id": summary["case_id"],
        "case_saved": True,
        "case_status": summary["case_status"],
        "linkage_status": "linked",
        "conversation_status": final_status,
        "resolution_status": summary["resolution_status"],
        "support_follow_up_required": (
            summary["support_follow_up_required"]
        ),
        "recommended_next_action": (
            diagnostic_result["recommendation"]
        ),
    }