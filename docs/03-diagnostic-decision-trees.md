# Diagnostic Decision Trees

## Operating rules

- Diagnose the affected control channel before choosing a workflow.
- “Remote control” means cloud-based control from anywhere, not a handheld battery remote.
- A working general internet connection does not prove that an individual device is cloud-connected.
- The Sternet Smart app currently exposes a cloud-connectivity status feature. Ask the customer to open it and report the displayed status; mark this as customer-reported unless SmartAssist has an authorized integration.
- For pairing and full product capability, 2.4 GHz Wi-Fi is essential.
- `ST_Smart` is the temporary hotspot broadcast by the device during pre-pairing setup. It is not the customer's home Wi-Fi network.
- Keep customer-reported, app-displayed, agent-verified and AI-inferred information separate.
- Use only instructions validated for the identified product model and documentation version.
- Ask one high-value question at a time where possible.

## A. Entry triage

1. Ask: “What is not working: control in the Sternet Smart app, cloud control when you are away from home, Alexa voice control, Google Home voice control, or more than one of these?”
2. Ask which product/device is affected and whether one or multiple devices are affected.
3. Ask whether other devices in the same Sternet Smart account still work.
4. Ask when the problem began and whether there was a recent power interruption, router change, app/account change or device reconfiguration.
5. Select one or more workflows below.

## B. Cloud-status interpretation (shared diagnostic input)

Ask the customer to report the exact cloud-connectivity status shown inside the Sternet Smart app. Preserve the raw label and normalize it without changing the customer's wording. These are product-owner-confirmed labels; the interpretations below are conservative initial rules pending technical validation.

| Exact app label | Initial interpretation | Diagnostic branch | What SmartAssist must not assume |
|---|---|---|---|
| `Connected / Online` | The app reports cloud connectivity as connected. | Continue with the complaint-specific branch. For voice-only issues, check registered account and the relevant voice integration. For app-control issues, investigate device/account/app state. | Do not assume voice integrations or every end-to-end device command are healthy. |
| `Disconnected / Offline (Cloud Unreachable)` | The app reports cloud cannot currently be reached. | Check the affected device's Wi-Fi/network context and recent router/power changes. Follow the relevant cloud/app recovery sequence. | Do not assume the customer's phone internet proves the device has cloud connectivity; do not immediately reset. |
| `Local / LAN Only` | The app reports local-network-only operation; cloud availability is unconfirmed. | Ask whether control works on the home network and whether control from outside the home fails. Continue voice account/integration checks as appropriate. | Do not assert exact Alexa/Google or remote-control behavior until state semantics are validated. |
| `Reconnecting / Queued` | The app reports a pending or transitional state. | Ask the customer to refresh/recheck after a short wait. If it persists or contradicts behavior, escalate or continue with evidence-based checks. | Do not recommend reset or remove/re-add solely because this transitional label appears. |
| Any other label | Unknown status. | Preserve exact raw text and hand off if the value is important to next action. | Do not silently map it to a known state. |

### Status capture fields

Capture `cloud_status_raw_label`, `cloud_status_normalized_value`, `cloud_status_scope` (`device` / `account` / `unknown`), `cloud_status_source` (`customer_reported_in_app` / `app_screenshot` / future `authorized_integration`) and report timestamp. The MVP must label this as customer-reported. Do not assume whether the app status is device-specific or account-wide until confirmed.

## C. Disabled device card / app cannot control device

**Historical support workflow supplied by product owner:** check Wi-Fi → remove the device and add it again → if unresolved, reset and re-pair the device. Reset/re-pair was described as the ultimate fix for many problems.

### Diagnostic questions

- Is the card greyed out, labelled offline, disabled, or showing an error?
- Can the customer control other Sternet Smart devices in the same account?
- Is the issue limited to one device?
- Is the customer's home Wi-Fi 2.4 GHz?
- What does the cloud-connectivity status inside the Sternet Smart app display?
- Has the home Wi-Fi/router/password changed recently?
- What product model is affected?

### Workflow

1. **Check Wi-Fi and interpret app cloud status.** Ask the customer to report the exact cloud-status label and follow section B. Confirm the 2.4 GHz requirement when pairing or full product capability is relevant. The exact status must be recorded as customer-reported.
2. **Remove and re-add the affected device.** Explain that the device may need to be configured again. Ask for confirmation before proceeding.
3. **Verify app control and status transition.** Ask the customer to test the affected device and, separately, one other device. Re-check the app status after any recovery step; record both the before and after values.
4. **If still unresolved, consider reset and re-pair.** First confirm the exact product model and retrieve its approved reset instructions. Explain that reset may remove existing configuration. Do not improvise a reset sequence.
5. **If still unresolved, escalate.** Include device model, app card state, 2.4 GHz confirmation, exact in-app cloud status, re-add result and reset result (if performed).

### Branches

- If all devices fail, investigate shared account, app, network or service conditions; do not assume an individual device fault.
- If one device fails and others work, continue with device-specific checks.
- If app control works but cloud control from outside the home fails, use workflow C.

## D. Cloud-based remote control from anywhere fails

**Terminology:** This is cloud-based device control from outside the home. It is not a physical remote.

### Diagnostic questions

- Does control work when the customer is connected to the home Wi-Fi?
- Does it fail only when the customer is away from home or using mobile data?
- What does the cloud-connectivity status inside the Sternet Smart app display?
- Do other devices work remotely?
- Has the Sternet Smart account or router changed?

### Workflow

1. Establish whether in-home app control works, if this comparison is supported by the product.
2. Establish whether the problem affects one device or all devices.
3. Ask the customer to check the cloud-connectivity status feature in the Sternet Smart app and report the exact status.
4. If the status is unavailable, unclear or inconsistent with observed behavior, create a support handoff. Do not invent a status or claim that SmartAssist queried the app.
5. Compare app control, away-from-home control and status result. Escalate unresolved or contradictory cases.

## E. Alexa voice control fails while Sternet Smart app control works

**Historical support workflow supplied by product owner:** verify registered Sternet Smart account (guest login is not eligible for voice control) → check cloud-connectivity status in the Sternet Smart app → remove device from Alexa app → rediscover device.

### Diagnostic questions

- Does the affected device work from the Sternet Smart app right now?
- Is the customer using a registered Sternet Smart account or guest login?
- What does the cloud-connectivity status inside the Sternet Smart app display?
- Is the device visible in the Alexa app?
- Does Alexa report the device unavailable, fail to find it, or acknowledge the command without changing the light?
- Are other Sternet Smart devices working through Alexa?
- Has the device been renamed or newly added? The supplied Alexa guide says newly added devices need discovery again and renamed devices may need rediscovery.

### Workflow

1. If the customer uses guest login, explain that voice control requires a registered Sternet Smart account. Do not collect credentials. Route account/device migration questions through an approved support process.
2. Ask the customer to check the cloud-connectivity status inside the Sternet Smart app and record the exact displayed value as customer-reported.
3. Apply the status-specific rules in section B. `Connected / Online` is a positive cloud signal but does not prove Alexa integration is healthy. `Disconnected / Offline (Cloud Unreachable)` or `Local / LAN Only` means cloud availability is not confirmed; investigate that path before voice rediscovery. For `Reconnecting / Queued`, ask the customer to refresh/recheck after a short wait and do not reset solely because of this state.
4. Guide the customer to remove the affected device from the Alexa app and rediscover devices using the current approved Alexa instructions.
5. Test a simple voice command and record the outcome.
6. If unresolved, escalate with app status, account type, Alexa visibility and rediscovery outcome.

## F. Google Home voice control fails while app control works

The supplied Google Home guide describes: open Google Home → Add → Set up Device → Works with Google → search for the Sternet Smart integration → sign in using Sternet Smart account credentials → confirm that linked devices appear. The product owner states that Google Home troubleshooting is similar in intent to Alexa but the exact steps differ.

### Diagnostic questions

- Does the device work in the Sternet Smart app?
- Is the customer using a registered Sternet Smart account or guest login?
- What does the Sternet Smart app's cloud-connectivity status display?
- Does the device appear in Google Home?
- Does Google Home show an unavailable state, fail discovery, or accept the voice command without controlling the light?
- Are other devices affected?

### Workflow

1. Verify registered Sternet Smart account eligibility.
2. Ask the customer to check and report the exact cloud-connectivity status inside the Sternet Smart app; apply section B and record scope as device/account/unknown.
3. Capture Google Home visibility and exact error/command behavior.
4. Use the Sternet Smart linking process documented in the supplied Google Home guide, subject to verifying current screen labels and integration listing.
5. Do not reuse Alexa's exact remove/rediscover steps unless the Google Home-specific procedure is confirmed.
6. If recovery steps are not validated or the issue remains unresolved, escalate with the captured evidence.

## G. Pairing and Wi-Fi clarification

- 2.4 GHz is essential for pairing and the product's full capability.
- `ST_Smart` is a temporary device hotspot used before pairing; it is not the customer's home router Wi-Fi.
- During pairing, the phone may be prompted to connect to the `ST_Smart` device hotspot. The customer then returns to the Sternet Smart app and selects the secured 2.4 GHz home Wi-Fi network for the device to join.
- Do not describe `ST_Smart` as the home Wi-Fi band or ask customers to use it for normal operation.
- Do not ask customers to share their Wi-Fi password in chat.

## H. Pattern-based investigation directions (not confirmed root causes)

| Observed pattern | Investigation direction |
|---|---|
| App card disabled; one device affected; cloud status abnormal | Device-specific connectivity or device/cloud communication; follow app-control recovery sequence |
| App card disabled; all devices affected | Shared account, app, network or service conditions |
| App works; Alexa and Google fail | Registered-account eligibility, in-app cloud status and separate voice integrations |
| App works; Alexa fails; Google works | Alexa-specific integration/discovery/command path |
| App works; Google fails; Alexa works | Google-specific integration/discovery/command path |
| App works at home; cloud remote fails away from home | Cloud/remote-access path; compare with in-app cloud status |
| Pairing fails on a non-2.4 GHz network | Explain 2.4 GHz requirement and distinguish device hotspot from home Wi-Fi |

## I. Escalation triggers

Escalate when:

- the cloud-connectivity status is unavailable, unknown, persists in `Reconnecting / Queued`, or contradicts observed behavior;
- the customer reports `Local / LAN Only` and the issue requires a cloud/voice conclusion that has not been technically validated;
- exact Google Home recovery steps are not validated;
- the exact product model/reset sequence is unknown;
- remove/re-add or approved reset/re-pair fails;
- there are signs of hardware damage, overheating, burning smell, water exposure or electrical risk;
- account/device association cannot be safely resolved;
- AI confidence is low or approved knowledge does not cover the issue.

## J. Resolution confirmation

Record each channel separately:

- Sternet Smart app control: resolved / not resolved / not tested
- Cloud-based remote control from outside home: resolved / not resolved / not tested
- Alexa voice control: resolved / not resolved / not tested / not applicable
- Google Home voice control: resolved / not resolved / not tested / not applicable

Also record the exact cloud-status raw label, normalized value, scope (device/account/unknown) and source (customer-reported in-app status, screenshot, or future authorized integration). Do not mark the case resolved unless the customer confirms the originally affected function works.
