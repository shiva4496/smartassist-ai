# Product Roadmap and Initial Backlog

## Roadmap

### Phase 0 — Product foundation
- Validate product families/models and customer-facing Sternet Smart naming.
- Confirm the 2.4 GHz requirement and document `ST_Smart` as the temporary device hotspot used before pairing.
- Capture screenshots and navigation for the in-app cloud-connectivity status feature.
- Encode the four confirmed cloud-status labels; validate state semantics, device/account scope and refresh behavior with product/engineering.
- Approve model-specific reset procedures.
- Validate the Google Home-specific remove/relink/rediscovery workflow.
- Finalize PRD, workflows and evaluation ground truth.

### Phase 1 — Diagnostic MVP
- Customer chat interface.
- Channel and issue classification.
- Structured diagnostic questions.
- Approved knowledge retrieval.
- Pairing guidance distinguishing device hotspot from 2.4 GHz home Wi-Fi.
- App-control decision tree: Wi-Fi/status check → remove/re-add → approved reset/re-pair if unresolved.
- Registered-account check for voice control.
- Customer-reported in-app cloud-status capture with exact raw label, normalized enum and device/account/unknown scope.
- Status-aware deterministic branches for Online, Offline/Cloud Unreachable, LAN Only and Reconnecting/Queued.
- Alexa remove-and-rediscover workflow.
- Google Home linking workflow, with recovery automation gated pending validation.
- Resolution confirmation and ticket summary.

### Phase 2 — Support agent workspace
- Ticket queue and case detail.
- Agent review of customer-reported cloud status and evidence.
- Conversation and action history.
- Knowledge article version display.
- Escalation reason and status.
- Basic complaint analytics.

### Phase 3 — Controlled integrations and optimization
- Assess secure Sternet Smart app/backend cloud-status integration (only with explicit authorization).
- Validate Google Home recovery workflow and enable automation.
- Add approved ticketing/CRM integration.
- Add language support and usability improvements.
- Analyze repeat issues and product improvement signals.

## Initial backlog

| ID | Task | Priority | Definition of done |
|---|---|---|---|
| SA-001 | Define control-channel taxonomy | P0 | App, cloud remote, Alexa, Google and pairing identified separately |
| SA-002 | Implement app-control decision tree | P0 | Wi-Fi/status check → remove/re-add → model-specific reset/re-pair |
| SA-003 | Explain pairing network roles | P0 | Clearly distinguishes temporary `ST_Smart` device hotspot from 2.4 GHz home Wi-Fi |
| SA-004 | Capture in-app cloud status | P0 | Customer can report exact app status; raw label, normalized enum, scope and source are recorded |
| SA-015 | Implement cloud-status state branches | P0 | Four confirmed labels trigger cautious, documented next-step logic; unknown labels are preserved and escalated |
| SA-005 | Add account type question | P0 | Guest vs registered captured; voice requirement explained |
| SA-006 | Implement Alexa recovery flow | P0 | Registered account + in-app cloud status + Alexa remove/rediscover |
| SA-007 | Validate Google Home recovery | P1 | Google-specific steps approved; no automatic reuse of Alexa workflow |
| SA-008 | Build knowledge source metadata | P0 | Product family, model, app version, source, status and review date captured |
| SA-009 | Build ticket summary | P0 | Facts, hypotheses, steps, outcomes and escalation included |
| SA-010 | Build resolution confirmation | P0 | Each control channel has its own outcome |
| SA-011 | Add safety guardrails | P0 | No password collection or unsafe electrical guidance |
| SA-012 | Build agent dashboard | P1 | Agent can inspect and update assigned cases |
| SA-013 | Add support analytics | P1 | Complaint mix, escalation, resolution and repeat contacts |
| SA-014 | Assess app/backend cloud-status integration | P2 | Authorization, security, data contract and audit reviewed |

## Suggested four-week execution plan

| Week | Focus | Deliverables |
|---|---|---|
| 1 | Product discovery and documentation | PRD, personas, decision trees, validated knowledge catalogue |
| 2 | AI/knowledge foundation | Knowledge ingestion, retrieval, issue classification, evaluation set |
| 3 | MVP workflows and interface | Chat, diagnostic branches, ticket handoff, agent view |
| 4 | Testing and portfolio release | Evaluation report, fixes, screenshots, demo and GitHub README |

This is a target for a portfolio MVP, dependent on source validation and development progress. It is not a commitment to production deployment.
