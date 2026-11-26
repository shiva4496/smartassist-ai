# Product Decisions, Assumptions and Open Questions

## Confirmed product-owner inputs

1. Sternet Smart is the main customer-facing brand and app identity used throughout the product ecosystem. Product-series naming should not be presented as a separate app or brand in customer instructions.
2. The general pairing guide is intended to cover multiple product types; model-specific reset steps still require model confirmation.
3. Common complaints include disabled product/device cards, inability to control devices, cloud-based remote-control failures, and Alexa/Google voice-control failures.
4. “Remote control” means cloud device control from anywhere, not a physical battery-powered remote.
5. For disabled app/device cards, the historical support sequence is Wi-Fi check → remove and re-add device → if unresolved, reset and re-pair. Reset/re-pair resolved many problems.
6. Voice control requires a registered Sternet Smart account; guest login is not eligible.
7. A cloud-connectivity status feature is currently available inside the Sternet Smart app for customers to view. The exact displayed values confirmed by the product owner are `Connected / Online`, `Disconnected / Offline (Cloud Unreachable)`, `Local / LAN Only`, and `Reconnecting / Queued`.
8. Voice issues often occur while Sternet Smart app control still works.
9. Historical Alexa support sequence: check registered account, check cloud status in the Sternet Smart app, remove device from Alexa app and rediscover it.
10. Google Home flow is similar in purpose to Alexa but the exact recovery steps differ. The supplied guide describes account linking through Google Home's Works with Google flow; the Google-specific recovery sequence still needs validation.
11. A 2.4 GHz connection is essential for pairing and using the products' full capabilities.
12. `ST_Smart` is a temporary device hotspot used before pairing. The phone connects to it when prompted, then the customer selects their 2.4 GHz home Wi-Fi network in the Sternet Smart app.

## Source-document observations

- The general Sternet Smart pairing guide specifies app setup, device pairing, 2.4 GHz Wi-Fi, WPA/WPA2 security, location permission, phone connection to the temporary `ST_Smart` device hotspot during pairing, one unpaired device powered on at a time, a recommended signal threshold written as greater than `-60 dB`, and an approximately 45-second connection wait. The signal unit and threshold wording should be technically verified before turning it into customer advice.
- The Alexa guide names the Sternet Smart skill, uses Sternet Smart account credentials, describes device discovery and says devices may need rediscovery after new devices are added or names changed.
- The Google Home guide's service/app naming is normalized to Sternet Smart based on the product owner's clarification. It describes Add → Set up Device → Works with Google → search the Sternet Smart integration → link the Sternet Smart account → confirm linked devices appear. Exact current screen labels and recovery steps still need validation.
- The product owner confirms the four visible cloud-status labels: `Connected / Online`, `Disconnected / Offline (Cloud Unreachable)`, `Local / LAN Only`, and `Reconnecting / Queued`. Exact navigation, whether status is account-wide or device-specific, detailed technical semantics and refresh behavior remain to be validated.

## Open questions requiring product/engineering validation

| Question | Why it matters | Owner / next action |
|---|---|---|
| Which product models are in current scope? | Reset and pairing steps may differ | Product owner to provide SKU/model list |
| What is the exact in-app path to cloud-connectivity status? | Needed for clear customer instructions | Capture current app screenshots and navigation |
| What are the precise technical semantics/control-channel implications of each of the four confirmed cloud-status labels? | Prevent incorrect AI interpretation | Confirm with product/engineering |
| Is cloud status account-wide or device-specific? | Determines diagnostic value for one-device failures | Confirm app behavior and capture screenshots |
| Does `Reconnecting / Queued` have a documented timeout or manual refresh action? | Prevent premature resets or indefinite waiting | Confirm app behavior; document approved wait/retry guidance |
| Can status values be stale, and how/when do they refresh? | Avoid basing actions on stale status | Confirm with app/product engineering |
| Does `ST_Smart` appear across all product types? | Ensure pairing instructions apply correctly | Validate model-by-model |
| Is “greater than -60 dB” the intended signal threshold and unit? | Manual wording may be imprecise | Confirm with engineering; do not silently correct |
| What are the exact current Google Home removal/relink/rediscovery steps? | Avoid incorrectly copying Alexa workflow | Obtain approved Google Home SOP |
| What is the approved reset procedure per model? | Reset is disruptive and varies | Obtain and approve official model-specific SOP |
| What safe account migration steps apply to guest users? | Prevent device/account access loss | Define approved account-support process |
| Is an authorized app/backend cloud-status integration available? | Could automate status retrieval later | Security/engineering review; not required for MVP customer-reported status |

## Decision log

| Decision | Current choice | Reason |
|---|---|---|
| Customer-facing brand/app name | Sternet Smart | Product-owner clarification |
| Control terminology | Cloud remote control, not physical remote | Product-owner clarification |
| Voice account eligibility | Registered Sternet Smart account required | Product-owner clarification |
| Cloud status in MVP | Customer checks status inside Sternet Smart app and reports exact label; SmartAssist stores raw + normalized value as customer-reported | Product-owner clarification; no direct SmartAssist integration confirmed |
| Cloud status vocabulary | Four values: `Connected / Online`, `Disconnected / Offline (Cloud Unreachable)`, `Local / LAN Only`, `Reconnecting / Queued` | Product-owner clarification |
| Cloud status interpretation | Conservative initial branches; exact technical implications/scope remain open | Avoid overclaiming beyond confirmed label text |
| 2.4 GHz requirement | Essential for pairing and full product capability | Product-owner clarification |
| `ST_Smart` network | Temporary device hotspot before pairing, not home Wi-Fi | Product-owner clarification and pairing guide |
| Alexa recovery | Check registered account and in-app cloud status, then remove affected device from Alexa and rediscover | Historical support workflow and supplied guide |
| Google Home | Use Sternet Smart naming; follow supplied linking flow; validate exact recovery steps separately | Product-owner clarification and supplied guide |
| App card recovery | Wi-Fi/status check → remove/re-add → approved reset/re-pair if unresolved | Historical support workflow |
| AI design | Deterministic decision tree + RAG + LLM | Keeps critical diagnosis and actions auditable |
