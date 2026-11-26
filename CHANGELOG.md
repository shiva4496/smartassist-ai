# Changelog

## 2026-11-25 — Product terminology and diagnostic updates

- Standardized customer-facing brand, app and integration references to Sternet Smart.
- Clarified that 2.4 GHz Wi-Fi is essential for pairing and full product capabilities.
- Clarified that `ST_Smart` is the temporary device hotspot used before pairing, separate from the customer's 2.4 GHz home Wi-Fi.
- Updated cloud-connectivity diagnostic: customers can view status inside the Sternet Smart app and report it to SmartAssist.
- Removed the obsolete assumption that cloud status is only available through an internal support system.
- Updated PRD, decision trees, architecture, knowledge articles, roadmap and evaluation examples.


## 2026-11-26 — Cloud-status state model (PRD v1.2)

- Added the four product-owner-confirmed Sternet Smart app cloud-status labels: `Connected / Online`, `Disconnected / Offline (Cloud Unreachable)`, `Local / LAN Only`, and `Reconnecting / Queued`.
- Added normalized enum values while preserving the exact raw label reported by the customer.
- Added cautious, status-specific diagnostic branches and explicit guardrails against treating LAN-only or reconnecting states as confirmed permanent failures.
- Added cloud-status scope (`device` / `account` / `unknown`) and source fields to the proposed case data model.
- Updated the PRD, diagnostic decision trees, account/cloud knowledge article, architecture, roadmap, evaluation metrics and test scenarios.
- Kept status semantics, scope, freshness and timeout behavior as product/engineering validation items.
