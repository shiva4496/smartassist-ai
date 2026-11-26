# Proposed Technical Architecture

## 1. Architecture principle

Use a **hybrid diagnostic architecture**:

- deterministic workflows for required checks, account eligibility, disruptive actions and escalation;
- retrieval-augmented generation (RAG) for approved product-specific knowledge;
- an LLM for language understanding, question phrasing and case summaries;
- customer-reported cloud status from the Sternet Smart app as an explicit input in the MVP;
- human support for unclear status, account migration, uncertain diagnoses and unvalidated procedures.

The LLM must not independently decide that a device is online, a customer account is eligible, or a reset procedure is correct.

## 2. Logical components

1. **Customer interface** — web chat and support request.
2. **Conversation orchestration API** — stores conversation state and invokes workflow logic.
3. **Diagnostic engine** — selects a channel-specific decision tree and validates allowed next steps.
4. **Knowledge retrieval service** — retrieves passages from approved, versioned Sternet Smart product documents.
5. **LLM adapter** — converts intent and retrieved context into concise customer-facing language; provider should be swappable.
6. **Ticket service** — stores issue, answers, actions, results and escalation summary.
7. **Agent workspace** — reviews cases where customer-reported cloud status is unclear, account association needs help, or hardware diagnosis is required.
8. **Analytics/evaluation service** — records anonymized outcome and model-quality events.

## 3. Example request flows

### Voice-only Alexa complaint

1. Customer reports: “Alexa cannot control my light, but the Sternet Smart app works.”
2. Intent classifier proposes `voice_control.alexa` and `app_control=working`.
3. Diagnostic engine asks whether the customer uses a registered Sternet Smart account or guest login.
4. If guest, explain that voice control requires a registered account and provide an approved support handoff for account/device migration questions.
5. If registered, ask the customer to check the cloud-connectivity status feature inside the Sternet Smart app and report the exact displayed value.
6. Store the value as `customer_reported_in_app`, not as an independently verified system result.
7. If status is consistent with connectivity, retrieve approved Alexa instructions and guide device removal/rediscovery.
8. Ask customer to test a voice command and record the result.

### Pairing flow

1. Customer reports a pairing issue.
2. Assistant confirms product/model and explains that 2.4 GHz is required for pairing and full capabilities.
3. Assistant explains that `ST_Smart` is the temporary device hotspot, not the home Wi-Fi network.
4. When prompted during setup, customer connects the phone to `ST_Smart`.
5. Customer returns to Sternet Smart app and selects their 2.4 GHz home Wi-Fi network.
6. Assistant records the outcome without collecting the home Wi-Fi password.

## 4. Data model (conceptual)

### support_cases
- id
- created_at / updated_at
- product_family / product_series / model
- issue_category
- affected_channels
- affected_device_count
- account_type
- wifi_band
- pairing_network_context (`ST_Smart` device hotspot / home Wi-Fi / unknown)
- status
- escalation_reason
- customer_confirmed_resolution

### diagnostic_events
- id
- case_id
- question_key
- answer_value
- answer_source (customer / app_screenshot / agent / authorized_integration)
- timestamp

### cloud_status_observations
- id
- case_id
- raw_label (exact text shown in the Sternet Smart app)
- normalized_value (`CONNECTED_ONLINE` / `DISCONNECTED_OFFLINE_CLOUD_UNREACHABLE` / `LOCAL_LAN_ONLY` / `RECONNECTING_QUEUED` / `UNKNOWN`)
- scope (`device` / `account` / `unknown`)
- status_source (`customer_reported_in_app` / `app_screenshot` / `authorized_integration` / `unknown`)
- affected_device_reference (pseudonymous, optional)
- observed_at
- interpretation_version

The MVP records customer-reported status. Direct reading from the app/backend is future scope and requires explicit authorization, a reviewed data contract and audit logging.

### troubleshooting_actions
- id
- case_id
- action_key
- knowledge_article_id / version
- customer_confirmed_attempt
- outcome
- timestamp

### knowledge_articles
- id
- title
- product_family
- product_series
- applicable_models
- source_document
- source_version
- status (draft / approved / deprecated)
- last_reviewed_at
- content

## 5. Knowledge ingestion

- Keep each source document, product series and model identifiable as metadata.
- Use Sternet Smart as the customer-facing brand/app/integration label in customer support content.
- Extract text and relevant diagrams/screenshots where needed.
- Chunk by troubleshooting task rather than arbitrary page size where possible.
- Attach metadata: product family, series/model, app name/version, source document, page/section, approval status and review date.
- Exclude drafts, deprecated instructions and unresolved conflicts from customer retrieval.
- Retrieve only approved knowledge matching the customer's product context.
- Show source references in the agent view.

## 6. LLM response contract

The model should return structured output such as:

```json
{
  "issue_category": "voice_control.alexa",
  "affected_channels": ["alexa"],
  "known_facts": ["Sternet Smart app control works"],
  "missing_information": ["account_type", "cloud_status_raw_label", "cloud_status_scope"],
  "next_question": "Are you using a registered Sternet Smart account or guest login?",
  "recommended_action_key": "ask_account_type",
  "cloud_status_raw_label": null,
  "cloud_status_normalized_value": "UNKNOWN",
  "cloud_status_scope": "unknown",
  "cloud_status_source": "unknown",
  "knowledge_sources": [],
  "requires_human_check": false,
  "safety_flags": []
}
```

The diagnostic engine, not the LLM text alone, must validate `recommended_action_key` against the current workflow state and approved action list. Cloud-status labels must be parsed through a fixed enum mapping; do not let the LLM invent or over-interpret status values. Preserve raw text and scope. Any cloud status supplied by the customer must remain labelled as customer-reported.

## 7. Security and privacy

- Keep model/API keys server-side and use environment variables.
- Add `.env` to `.gitignore`; commit only `.env.example` placeholders.
- Use role-based access for agent functions.
- Do not collect passwords, Wi-Fi keys or voice-assistant credentials.
- Mask or pseudonymize device identifiers in analytics.
- Do not connect to Sternet Smart production systems without written authorization and a reviewed security contract.
- Treat customer-provided status screenshots as potentially sensitive and redact account/device identifiers before storage.

## 8. Proposed MVP stack (not finalized)

- Frontend: React/Next.js or an AI-assisted app builder that exports maintainable code.
- Backend: server-side API (Node/TypeScript or Python).
- Database: Postgres/Supabase.
- Retrieval: Postgres full-text search plus vector search, or a managed vector store.
- Model: Gemini or OpenAI through a provider adapter.
- Workflow: deterministic application logic first; n8n may be used for notifications/prototyping but should not be the sole source of diagnostic truth.
- Analytics: PostHog or structured event logging.
- Version control: GitHub.

Choose the final stack after a small technical spike and cost/security review.
