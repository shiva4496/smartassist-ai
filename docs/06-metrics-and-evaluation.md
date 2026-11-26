# Metrics and Evaluation Plan

## 1. Product outcome metrics

| Metric | Definition | Why it matters |
|---|---|---|
| Self-service resolution rate | Eligible cases confirmed resolved by customer without human intervention / eligible cases | Measures successful self-service |
| First-contact resolution | Cases resolved in the initial support interaction / total eligible cases | Measures support effectiveness |
| Time to confirmed resolution | Time from issue start in SmartAssist to customer-confirmed resolution | Measures speed |
| Escalation rate | Cases escalated to a human / total cases | Highlights workflow coverage and unresolved issues |
| Repeat-contact rate | Resolved cases with same issue reported again within defined window / resolved cases | Helps detect superficial fixes |
| Reset rate | Cases requiring reset/re-pair / cases in the relevant workflow | Helps monitor disruption and documentation quality |
| Customer satisfaction | Post-interaction customer rating | Measures experience |

## 2. AI quality metrics

| Metric | Evaluation method |
|---|---|
| Issue classification accuracy | Correct control-channel/category against labelled scenario |
| Diagnostic question relevance | Expert review of whether each question affects next action |
| Grounded-answer rate | Response claims supported by approved source passages |
| Procedure correctness | Human review against approved steps and product applicability |
| Escalation precision | Escalation occurs for required/uncertain cases and avoids unnecessary escalation |
| Unsupported claim rate | Count unsupported technical claims per evaluated response |
| Unsafe recommendation rate | Count unsafe or unauthorized instructions; target is zero in the test set |
| Resolution-state accuracy | Correctly records resolved / unresolved / not tested for each channel |
| In-app cloud-status capture completeness | Eligible cases where the exact status displayed in Sternet Smart is captured / cases where cloud status is requested |
| Cloud-status label capture accuracy | Exact raw label is captured and mapped to the correct normalized enum |
| Cloud-status branch accuracy | Correct next action is selected for the reported label without overclaiming unvalidated semantics |

## 3. Proposed evaluation targets

These are proposed targets for an initial controlled evaluation, not achieved results or guaranteed production KPIs.

- Issue classification accuracy: at least 90% on a labelled evaluation set.
- Grounded-answer rate: at least 95% for knowledge-based troubleshooting answers.
- Procedure correctness: at least 95% under domain-expert review.
- Unsafe electrical or credential-handling recommendations: zero in the test set.
- Required escalation recall: 100% on explicitly marked mandatory-escalation scenarios.

## 4. Evaluation dataset

Start with 30–50 labelled cases and expand to 100 after initial review. Include:

- disabled device card;
- app control fails on one vs multiple devices;
- cloud-based remote access fails only away from home;
- Alexa voice control fails while app works;
- Google Home voice control fails while app works;
- guest account used for voice control;
- registered account but customer-reported in-app cloud status is offline/inconclusive;
- each of the four cloud-status labels (`Connected / Online`, `Disconnected / Offline (Cloud Unreachable)`, `Local / LAN Only`, `Reconnecting / Queued`);
- unknown cloud-status label, stale status or status that contradicts observed behavior;
- customer cannot locate cloud-status feature or cannot interpret its displayed value;
- `ST_Smart` device hotspot is confused with the 2.4 GHz home Wi-Fi network;
- device missing from voice assistant vs visible but command fails;
- recent device rename or newly added device;
- Wi-Fi changed / pairing constraints not met;
- unknown product model and reset request;
- unsafe electrical or damaged-device report.

## 5. Experiment design

Compare the assistant's output with expert-labelled expected:

1. issue category and affected control channel;
2. next best diagnostic question;
3. permitted next step;
4. required source document;
5. escalation decision;
6. final status.

Review errors by severity. Any unsafe instruction, fabricated cloud status, credential request, incorrect interpretation of an unvalidated status label or an action that treats `Local / LAN Only` or `Reconnecting / Queued` as a confirmed permanent failure, or model-inappropriate reset is a release-blocking defect.

## 6. Baseline and impact measurement

Before claiming business impact, collect a baseline from historical or pilot support cases where permitted:

- time to resolution;
- number of customer/agent interactions;
- number of steps repeated;
- reset/re-pair frequency;
- escalation rate;
- repeat-contact rate;
- customer satisfaction.

Compare like-for-like complaint categories in a pilot. Report sample size, timeframe and limitations. Simulated test results must be labelled as simulated and must never be presented as real customer outcomes.
