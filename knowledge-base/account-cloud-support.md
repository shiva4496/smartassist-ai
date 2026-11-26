# Knowledge Article — Account Eligibility and Cloud Connectivity

- **Article ID:** KB-ACCOUNT-CLOUD-001
- **Source:** Product-owner clarification
- **Status:** Draft; exact navigation, status scope and state semantics require product/engineering validation

## Account eligibility for voice control

Voice control requires a registered Sternet Smart account. Guest login is not eligible for voice control.

Customer-facing explanation:

> Voice control requires a registered Sternet Smart account. Please check whether you are signed in using a registered account or guest access. If you need help moving from guest access to a registered account, support can guide you through the approved process. Do not share your password in this chat.

Do not automatically convert guest accounts, move devices or merge account data. Any migration procedure needs an approved support SOP.

## Customer-visible cloud-connectivity status

A cloud-connectivity status feature is available inside the Sternet Smart app. The product owner has confirmed these exact displayed values:

| Exact app label | Normalized value | Safe initial interpretation | Required assistant behavior |
|---|---|---|---|
| `Connected / Online` | `CONNECTED_ONLINE` | The app reports cloud connectivity as connected. It does not prove that a voice-assistant integration or every device command is healthy. | Continue with account, device and platform-specific checks based on the customer's complaint. |
| `Disconnected / Offline (Cloud Unreachable)` | `DISCONNECTED_OFFLINE_CLOUD_UNREACHABLE` | The app reports that cloud connectivity cannot currently be reached. A working internet connection on the customer's phone does not prove that the device is cloud-connected. | Check the affected device's Wi-Fi/network context and recent router/power changes. Follow the app/cloud workflow before considering disruptive recovery. |
| `Local / LAN Only` | `LOCAL_LAN_ONLY` | The app reports a local-network-only state; cloud availability is not confirmed. The exact effect on individual control channels is not yet validated. | Ask whether app control works while the customer is on the home network and whether away-from-home control fails. Do not claim voice control must fail; treat cloud-dependent behavior as unconfirmed. |
| `Reconnecting / Queued` | `RECONNECTING_QUEUED` | The app reports a transitional or pending state. Exact transition and timeout semantics are not yet validated. | Ask the customer to refresh/recheck after a short wait. Do not reset solely because this value is displayed. Escalate if it persists or conflicts with observed behavior. |

An unrecognized value must be recorded as `UNKNOWN`, preserving the original text. Never silently map an unknown label to one of the four known states.

### Customer workflow

1. Open the Sternet Smart app.
2. Locate the cloud-connectivity status feature.
3. If the app associates a status with an individual device, select the affected device; otherwise report the scope as unknown/account-level rather than assuming.
4. Read the exact label shown and report it to SmartAssist.
5. If the label is `Reconnecting / Queued`, refresh/recheck after a short wait; no fixed wait duration is currently documented.
6. Report whether app control works on the home network and whether cloud remote control works from outside the home, where relevant.
7. If status is unavailable, unclear, persistent or contradictory to observed behavior, request a support handoff.

### Status-specific diagnostic branches

#### `Connected / Online`

- Treat this as a positive cloud-status signal, not proof that all services are healthy.
- For voice-only failures, check registered Sternet Smart account eligibility, then continue with the relevant Alexa or Google Home workflow.
- For app-control failures despite this value, investigate device/account association, app state and device-specific command behavior. Do not skip the historical app troubleshooting sequence if it remains appropriate.

#### `Disconnected / Offline (Cloud Unreachable)`

- Explain that phone internet access and device cloud connectivity are different checks.
- Ask whether the affected device recently experienced power interruption, router change, Wi-Fi credential change or signal changes.
- Confirm 2.4 GHz requirements when pairing or full product capability is relevant. Do not confuse the home Wi-Fi network with the temporary `ST_Smart` device hotspot used during pairing.
- Follow the documented Wi-Fi check → remove/re-add → approved model-specific reset/re-pair sequence for unresolved app/device-card issues.

#### `Local / LAN Only`

- Treat cloud availability as unconfirmed, even if local-network control may be available.
- Ask the customer to test control while connected to the same home network and, if relevant, from outside the home.
- For voice-control issues, still verify registered account eligibility and capture whether the device appears in the voice assistant.
- Do not assert the precise behavior of Alexa, Google Home or away-from-home control until engineering validates the state semantics.

#### `Reconnecting / Queued`

- Treat as a pending/transitional state, not a confirmed permanent failure.
- Ask the customer to refresh/recheck after a short wait and report whether the label changes.
- Do not recommend remove/re-add or reset solely because this state appears. Continue only if the state persists or additional diagnostics support another action.

## Data capture requirements

Store the following fields for each status observation:

- `cloud_status_raw_label`: exact text displayed in the app;
- `cloud_status_normalized_value`: one of the four normalized values or `UNKNOWN`;
- `cloud_status_scope`: `device`, `account` or `unknown`;
- `cloud_status_source`: `customer_reported_in_app`, `app_screenshot` or future `authorized_integration`;
- `cloud_status_reported_at`: timestamp of customer report;
- `affected_device_reference`: pseudonymous identifier only, if applicable.

Do not claim SmartAssist independently checked cloud status when the customer merely reported what they saw.

## Open validation items

- Exact navigation path to the status feature.
- Whether the status is device-specific, account-wide, or both.
- Exact technical meaning and control-channel implications of each label.
- Whether `Reconnecting / Queued` changes automatically, what refresh action is needed and expected timeout behavior.
- Whether the app status is updated in real time or can be stale.

## AI restrictions

- Do not infer device cloud connectivity from general internet access.
- Do not equate `Connected / Online` with successful Alexa/Google integration.
- Do not equate `Local / LAN Only` with a confirmed hardware failure.
- Do not recommend a reset solely because the status is `Reconnecting / Queued`.
- Preserve unknown labels verbatim and escalate rather than guessing.
- Do not expose internal endpoints, credentials or implementation details.
