# SmartAssist AI

**AI-powered diagnostic and customer-support copilot for the Sternet Smart lighting ecosystem.**

SmartAssist AI is an independent portfolio project based on Sternet Smart product guides and historical support workflows shared by the product owner. It is designed to identify which control path is failing, ask targeted diagnostic questions, retrieve approved product instructions, guide customers through progressive troubleshooting, and prepare useful support summaries.

> **Project status:** Product discovery and PRD v1.2. This repository currently contains product documentation, structured knowledge articles and an evaluation plan. It does not yet contain a working AI application or a live integration with Sternet Smart production systems, Alexa or Google Home.

## Product terminology and setup facts

- **Sternet Smart** is the customer-facing brand and main mobile app name used throughout this project. References to the Sternet Smart product series and companion integration are normalized to this brand in customer-facing guidance.
- **2.4 GHz Wi-Fi is essential** for pairing and using the products' full capabilities.
- **`ST_Smart` is the temporary device hotspot** broadcast for the pre-pairing setup flow. It is not the customer's home Wi-Fi network. The phone temporarily connects to this device hotspot when prompted; the customer then selects their secured 2.4 GHz home Wi-Fi network in the Sternet Smart app.
- **Cloud connectivity status is visible inside the Sternet Smart app.** Customers can report one of four displayed values: `Connected / Online`, `Disconnected / Offline (Cloud Unreachable)`, `Local / LAN Only`, or `Reconnecting / Queued`. SmartAssist must capture the exact label as customer-reported. The precise technical meaning, status scope (device vs account) and refresh behavior still need product/engineering validation.
- **Voice control requires a registered Sternet Smart account.** Guest login is not eligible for voice control, based on the product owner's historical support rule.
- **“Remote control” means cloud-based device control from anywhere**, not a handheld, battery-powered remote.

## The problem

Customers may see a disabled device card, lose app or cloud-based remote control, or find that Alexa/Google voice commands fail. A working general internet connection does not by itself prove that the affected device is cloud-connected or correctly linked to a voice assistant.

A generic chatbot that immediately recommends restarting Wi-Fi or resetting a device is not sufficient. SmartAssist should first identify the affected control channel, use the in-app cloud connectivity status where relevant, verify registered-account eligibility for voice control, and follow the appropriate product-specific workflow.

## Product goals

1. Distinguish Sternet Smart app control, cloud-based remote control, Alexa and Google Home control.
2. Use 2.4 GHz as an essential setup and full-capability requirement, and correctly explain the separate role of the temporary `ST_Smart` device hotspot.
3. Use the cloud-connectivity status visible in the Sternet Smart app as a first-line diagnostic signal.
4. Reduce unnecessary resets by following Wi-Fi check → remove/re-add → approved model-specific reset/re-pair only when unresolved.
5. Verify registered-account eligibility before voice-integration troubleshooting.
6. Evaluate classification, answer grounding, workflow correctness, resolution confirmation and safety before live deployment.

## Primary support journeys

| Journey | Initial workflow |
|---|---|
| Disabled device card / app cannot control device | Check 2.4 GHz home Wi-Fi and in-app cloud status → remove/re-add affected device → reset/re-pair only if unresolved and exact model procedure is approved |
| Alexa voice control fails while app control works | Confirm registered Sternet Smart account → capture the exact in-app cloud status → if cloud is not confirmed, investigate that path first → otherwise guide Alexa-specific device removal and rediscovery using approved instructions |
| Google Home voice control fails while app control works | Confirm registered account → capture exact cloud status → follow Sternet Smart linking steps and a separately validated Google Home recovery workflow |
| Cloud-based remote control from away from home fails | Compare in-home app control with away-from-home control → check in-app cloud status → escalate if the displayed state is unclear or the issue persists |
| Pairing / setup issue | Explain temporary `ST_Smart` device hotspot → connect phone to it when prompted → select the customer's secured 2.4 GHz home Wi-Fi in the app |

## Repository map

- [`docs/01-product-brief.md`](docs/01-product-brief.md) — vision, problem, users and scope
- [`docs/02-prd.md`](docs/02-prd.md) — formal product requirements and acceptance criteria
- [`docs/03-diagnostic-decision-trees.md`](docs/03-diagnostic-decision-trees.md) — channel-specific diagnostic logic
- [`docs/04-user-personas-and-journey.md`](docs/04-user-personas-and-journey.md) — users and customer journeys
- [`docs/05-roadmap-and-backlog.md`](docs/05-roadmap-and-backlog.md) — roadmap and backlog
- [`docs/06-metrics-and-evaluation.md`](docs/06-metrics-and-evaluation.md) — metrics and evaluation plan
- [`docs/07-technical-architecture.md`](docs/07-technical-architecture.md) — proposed system architecture
- [`docs/08-product-decisions-and-open-questions.md`](docs/08-product-decisions-and-open-questions.md) — decision log and remaining validations
- [`knowledge-base/`](knowledge-base/) — structured product and troubleshooting knowledge
- [`evaluation/test-scenarios.md`](evaluation/test-scenarios.md) — initial test scenarios
- [`evaluation/ground-truth-template.csv`](evaluation/ground-truth-template.csv) — labelled test-case template

## Evidence labels

This project separates:

- **Documented:** stated in supplied Sternet Smart guides (for example, pairing instructions and Alexa/Google linking steps).
- **Historical support workflow:** shared by the product owner from prior customer-support experience (for example, disabled-card recovery and account eligibility for voice control).
- **To validate:** details requiring engineering/product confirmation (for example, cloud-status semantics and scope, product-model reset instructions and the current Google Home rediscovery flow).

## Proposed implementation direction

Use a hybrid system:

- deterministic workflow logic for account eligibility, channel-specific diagnostics, destructive actions and escalation;
- retrieval-augmented generation (RAG) for approved product-specific knowledge;
- an LLM for understanding customer language, asking follow-up questions and summarizing cases;
- the four exact customer-reported in-app cloud-status values as an input; do not infer status from general internet access;
- human support for unclear status, account migration, hardware concerns and unvalidated procedures.

## Safety and privacy

- Never expose API keys or internal credentials in the browser or repository.
- Do not collect Sternet Smart, home Wi-Fi, Alexa or Google passwords in chat.
- Do not ask customers to open controllers, modify wiring or handle live electrical components.
- Do not recommend reset/re-pair until less disruptive checks are complete and the exact model-specific procedure is available.
- Do not claim SmartAssist has independently read the Sternet Smart app's cloud status unless a real, authorized integration exists. In the MVP, ask the customer to report what the app displays.
- Use synthetic or anonymized test data. Do not upload customer personal information or confidential support records.

## Current status

- [x] Primary complaint categories captured
- [x] Remote-control terminology clarified as cloud-based control from anywhere
- [x] Registered-account requirement for voice control captured
- [x] Customer-visible cloud status inside Sternet Smart app captured
- [x] Four exact cloud-status labels captured and added to the diagnostic taxonomy
- [x] 2.4 GHz requirement and `ST_Smart` temporary device hotspot distinction captured
- [x] Historical app-control recovery sequence captured
- [x] Alexa and Google Home integration guidance captured with validation gates where needed
- [ ] Confirm exact cloud-status screen location, per-device vs account scope, state semantics and refresh behavior
- [ ] Confirm product-model inventory and model-specific reset procedures
- [ ] Validate exact Google Home removal/relink/rediscovery flow
- [ ] Build knowledge ingestion and diagnostic workflow MVP
- [ ] Evaluate with labelled support scenarios

## Disclaimer

SmartAssist AI is an independent portfolio prototype. It is not an official Sternet Smart support channel and is not connected to Sternet Smart production systems. Obtain permission before publishing proprietary manuals, company-owned assets or non-public support material.
