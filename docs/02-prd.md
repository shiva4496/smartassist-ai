# Product Requirements Document — SmartAssist AI

- **Version:** 1.2
- **Status:** Draft for product/technical validation
- **Product:** SmartAssist AI
- **Domain:** Smart lighting / IoT customer support
- **Customer-facing brand and primary app:** Sternet Smart

## 1. Background

Historical support experience indicates four recurring complaint groups:

1. Product/device card is disabled or the device cannot be controlled in the Sternet Smart app.
2. Cloud-based remote control from anywhere is not working. “Remote control” does not mean a physical battery-powered remote.
3. Alexa voice control is not working, often while Sternet Smart app control still works.
4. Google Home voice control is not working, often while Sternet Smart app control still works.

Voice control requires a registered Sternet Smart account; guest login is not eligible. The Sternet Smart app currently provides a cloud-connectivity status feature that customers can view. The four displayed values supplied by the product owner are `Connected / Online`, `Disconnected / Offline (Cloud Unreachable)`, `Local / LAN Only`, and `Reconnecting / Queued`. SmartAssist must capture the exact displayed label as customer-reported and use a cautious, status-specific diagnostic branch. The precise technical semantics, whether the status is per-device or account-wide, and refresh behavior still require product/engineering validation. The prototype does not have a direct app integration and must not claim to read the status itself.

For pairing and full product capability, a 2.4 GHz connection is essential. During pairing, `ST_Smart` is a temporary hotspot broadcast by the device; it is not the customer's home router network. The phone temporarily connects to this device hotspot when prompted, then the customer selects the 2.4 GHz home Wi-Fi network in the Sternet Smart app.

## 2. Goals

- G1: Correctly identify the affected control channel(s).
- G2: Apply historical Sternet Smart troubleshooting workflows in the right order.
- G3: Explain the 2.4 GHz requirement and distinguish the device hotspot from home Wi-Fi.
- G4: Use customer-visible cloud-connectivity status in the Sternet Smart app as a diagnostic input.
- G5: Verify registered-account eligibility before voice-integration troubleshooting.
- G6: Give model-specific, grounded instructions and avoid unsupported steps.
- G7: Produce complete diagnostic summaries for escalation.
- G8: Measure classification quality, grounding, procedure correctness, resolution confirmation and safety.

## 3. Non-goals

- Direct device control or firmware changes.
- Automatically reading app status until an authorized integration exists.
- Collecting or storing passwords.
- Automatically deleting, resetting or re-pairing devices.
- Treating all product models as having identical reset sequences.
- Claiming guaranteed resolution.

## 4. Users and permissions

| Role | Capabilities |
|---|---|
| Customer | Describe issue, answer diagnostics, check and report in-app cloud status, view approved guidance, confirm outcome, request support |
| Support agent | View ticket, help interpret status, add approved resolution, clarify account/device association and escalate |
| Knowledge administrator | Add/update approved manuals and troubleshooting entries; mark versions and applicability |
| Product/quality analyst | Review anonymized issue categories, workflow outcomes and evaluation results |

## 5. Functional requirements

### FR-001 — Identify control channel (P0)
The assistant must classify the issue as one or more of: Sternet Smart app control, cloud-based remote control, Alexa voice control, Google Home voice control, pairing/connectivity, or unknown.

**Acceptance criteria**
- “Remote control” is interpreted as cloud-based control from anywhere, not a handheld remote.
- If ambiguous, ask whether the customer means control from outside the home.
- Multiple affected channels can be recorded in one case.

### FR-002 — Capture product and device context (P0)
Capture product category/model if known, device name, number of affected devices, when the issue began, and whether other devices still work.

**Acceptance criteria**
- Do not invent a model or product capability.
- If model is unknown and a reset procedure is requested, pause and request identification or human support.

### FR-003 — Pairing and Wi-Fi guidance (P0)
Explain that 2.4 GHz Wi-Fi is essential for pairing and full product capability. Distinguish the temporary `ST_Smart` device hotspot from the customer's home Wi-Fi.

**Acceptance criteria**
- State clearly that `ST_Smart` is the temporary hotspot broadcast by the device during pre-pairing setup, not the home router SSID.
- Explain that the phone may need to connect to `ST_Smart` when prompted, then the customer selects their 2.4 GHz home Wi-Fi in the app.
- Do not tell the customer that connecting the phone to `ST_Smart` completes home-network configuration.
- Do not ask the customer to disclose the home Wi-Fi password in chat.
- Use other pairing conditions only when supported by the applicable product guide.

### FR-004 — App/device-card troubleshooting (P0)
Follow the historical sequence: check Wi-Fi and the in-app cloud-connectivity status; remove and re-add the affected device; if unresolved, use the approved model-specific reset and re-pair procedure.

**Acceptance criteria**
- Ask whether other devices in the same account can be controlled.
- Ask the customer to check the cloud-connectivity status inside the Sternet Smart app and report the exact displayed status.
- Do not claim SmartAssist has independently verified the status unless a real authorized integration exists.
- Explain that remove/re-add or reset/re-pair may require setup again.
- Obtain customer confirmation before disruptive actions.
- Never imply a reset is guaranteed to fix the issue.

### FR-005 — Registered-account eligibility for voice control (P0)
Before voice-integration troubleshooting, establish whether the customer uses a registered Sternet Smart account or guest login.

**Acceptance criteria**
- Guest login is identified as ineligible for voice control, based on the product owner's historical rule.
- Explain that voice control requires a registered Sternet Smart account.
- Do not request the customer's password.
- Do not change accounts or migrate devices automatically; use an approved account-support process.

### FR-006 — In-app cloud-connectivity status (P0)
For voice failures and relevant app/cloud-control issues, ask the customer to open the Sternet Smart app's cloud-connectivity status feature and report the exact displayed value.

**Supported customer-visible values**

| Exact app label | Initial diagnostic interpretation | SmartAssist behavior |
|---|---|---|
| `Connected / Online` | The app reports that cloud connectivity is connected. This does not prove that Alexa/Google integration or every device command is working. | Continue with the relevant account, device and voice-platform checks. Do not assume the whole issue is resolved. |
| `Disconnected / Offline (Cloud Unreachable)` | The app reports that the cloud cannot currently be reached. The customer's phone having internet does not prove the device has cloud connectivity. | Investigate the affected device's Wi-Fi/network state and recent router/power changes; follow the relevant app-control or cloud-control workflow. Do not jump directly to reset. |
| `Local / LAN Only` | The app reports a local-network-only state; cloud availability is not confirmed. Exact control-channel implications need validation. | Ask whether control works while the phone is on the home network and whether away-from-home control fails. Treat voice/cloud availability as unconfirmed; do not assert a root cause. |
| `Reconnecting / Queued` | The app reports a transitional or pending state. Exact transition and timeout behavior need validation. | Ask the customer to refresh/recheck after a short wait. Do not recommend reset solely because this state is displayed. Escalate if it persists or conflicts with behavior. |

**Acceptance criteria**
- Preserve the exact raw label and map it to a controlled normalized value: `CONNECTED_ONLINE`, `DISCONNECTED_OFFLINE_CLOUD_UNREACHABLE`, `LOCAL_LAN_ONLY`, `RECONNECTING_QUEUED`, or `UNKNOWN`.
- Record the value as `customer_reported_in_app` unless a future authorized integration reads it directly.
- Capture status scope as `device`, `account`, or `unknown`; do not assume scope until confirmed by the app behavior.
- Ask for a screenshot only if the customer is comfortable and it contains no sensitive information.
- Do not infer device cloud connectivity from the customer's general internet connection.
- Do not equate `Connected / Online` with successful voice integration or successful end-to-end device control.
- If the status is unavailable, unknown, persists in a transitional state, or contradicts observed behavior, create a support handoff.
- Exact navigation path, technical semantics, scope and refresh behavior remain validation items.

### FR-007 — Alexa troubleshooting (P0)
When app control works but Alexa voice control fails, confirm registered account, check the in-app cloud status, then guide removal of the affected device from the Alexa app and rediscovery.

**Acceptance criteria**
- Confirm whether the device is visible in Alexa and whether it reports unavailable or simply ignores commands.
- Use the Sternet Smart Alexa guide's current skill and linking instructions.
- Ask the customer to rediscover devices after removal, following the approved flow.
- Record whether voice control works after rediscovery.

### FR-008 — Google Home troubleshooting (P1, workflow validation)
Provide a separate Google Home workflow using Sternet Smart as the customer-facing app/integration brand. The supplied guide describes Google Home → Add → Set up Device → Works with Google → search for the Sternet Smart integration → link using Sternet Smart account credentials → confirm devices appear. The product owner states that Google Home recovery is similar to Alexa but the exact steps differ.

**Acceptance criteria**
- Do not automatically reuse Alexa removal/rediscovery steps for Google Home.
- Use Sternet Smart naming in customer-facing instructions.
- Validate the current integration listing/name and exact Google Home-specific remove/relink/rediscovery process before automating recovery instructions.
- Store approved steps with product/app version and last-reviewed date.

### FR-009 — Grounded knowledge retrieval (P0)
Retrieve relevant passages from approved product documents and support procedures.

**Acceptance criteria**
- Responses reference the relevant internal knowledge article in the agent view.
- If no approved source supports an answer, say so and escalate.
- Resolve product-series naming differences by using Sternet Smart as the customer-facing brand while preserving model/series metadata only where it helps identify product applicability.
- Do not merge incompatible product-specific reset steps or network instructions.

### FR-010 — Resolution confirmation (P0)
Confirm each affected channel separately after troubleshooting.

**Acceptance criteria**
- Record app control, cloud remote control, Alexa and Google results independently.
- A ticket is not marked resolved solely because the customer completed instructions.
- Customer must confirm the affected function works, otherwise keep unresolved or escalate.

### FR-011 — Ticket and handoff summary (P0)
Create a structured record of complaint, product, affected channels, answers, checks, steps attempted, outcomes, hypotheses and escalation reason.

**Acceptance criteria**
- Distinguish customer-reported facts, app-displayed/customer-reported status, agent-verified facts and AI-generated hypotheses.
- Include timestamps and knowledge article versions.
- Never put customer passwords or Wi-Fi credentials in the ticket.

### FR-012 — Safety and security controls (P0)
Block unsafe electrical instructions and protect credentials.

**Acceptance criteria**
- Do not instruct customers to open controllers, modify wiring or work on live electrical components.
- Do not ask for Wi-Fi, Sternet Smart, Alexa or Google passwords.
- Do not recommend model-agnostic resets.
- Escalate electrical damage, overheating, burning smell, water exposure or exposed wiring.

## 6. Conversation flow requirements

1. Identify the complaint in the customer's own words.
2. Identify control channel(s) and affected device(s).
3. Ask high-value questions based on the selected workflow.
4. Retrieve the correct, applicable knowledge article.
5. For pairing, explain `ST_Smart` device hotspot versus 2.4 GHz home Wi-Fi.
6. For relevant control issues, capture the exact cloud-status value in the Sternet Smart app and follow the status-specific branch in the diagnostic decision tree.
7. Present one safe step at a time, explaining why it is relevant.
8. Capture the result before moving to the next step.
9. Escalate if app status is unclear, account association is uncertain, or product instructions are missing.
10. Confirm each affected control channel independently and produce a concise case summary.

## 7. Data requirements

Minimum case fields:

- case_id; created_at; product_family; product_series; model;
- masked/pseudonymous device_identifier;
- customer_issue_text; affected_channels[]; number_of_devices_affected;
- other_devices_working; account_type (registered/guest/unknown);
- app_control_status; cloud_remote_status; alexa_status; google_home_status;
- wifi_band (2.4GHz/other/unknown);
- pairing_network_context (`ST_Smart` device hotspot / home Wi-Fi / unknown);
- cloud_status_raw_label; cloud_status_normalized_value; cloud_status_scope (device/account/unknown); cloud_status_source (customer_reported_in_app/app_screenshot/authorized_integration/unknown); cloud_status_reported_at;
- diagnostic_answers[]; actions_attempted[]; action_outcomes[];
- knowledge_sources[] with versions; hypotheses[] with uncertainty labels;
- escalation_reason; customer_resolution_confirmation.

Do not store secrets or raw passwords.

## 8. Prioritization

**P0:** Channel identification, pairing/Wi-Fi requirements, device-hotspot explanation, app troubleshooting, registered-account check, typed in-app cloud-status capture and interpretation, Alexa workflow, grounded retrieval, escalation, resolution confirmation and safety.

**P1:** Google Home recovery after exact workflow validation, richer agent dashboard, analytics and trend reporting.

**P2:** Authorized app/backend cloud-status integration, proactive issue detection, multilingual voice support and external ticketing integrations.

## 9. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Confusing `ST_Smart` with home Wi-Fi | Explicitly label it as the temporary device hotspot used before pairing |
| Wrong Wi-Fi band recommended | State that 2.4 GHz is essential for pairing and full capability |
| AI invents or over-interprets cloud status | Store exact customer-reported label and scope; use conservative mappings; require authorized integration for automated reads |
| Wrong model instructions | Product/model applicability metadata; ask model before reset |
| Unnecessary reset causes setup burden | Progressive troubleshooting and explicit confirmation |
| Voice issue incorrectly treated as device failure | Separate app and voice workflows; verify account and in-app cloud status |
| Sensitive credentials exposed | Never request passwords; redact secrets from logs |
| Unsafe electrical advice | Safety policy and human escalation |

## 10. Release acceptance criteria

MVP can be considered ready for a controlled demo when:

- all P0 requirements have passing tests;
- the initial evaluation set is labelled and reviewed by a domain expert;
- model-specific reset instructions are approved or excluded;
- Google Home recovery remains gated until its exact current steps are validated;
- cloud status is clearly marked as customer-reported unless directly integrated; all four supported labels are handled without overclaiming their technical meaning;
- no secrets are present in code, test data or Git history;
- unresolved cases can be escalated without the assistant claiming a resolution.
