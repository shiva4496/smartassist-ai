# User Personas and Customer Journeys

## Persona 1 — Sternet Smart customer

**Goal:** Get a device working without repeating troubleshooting steps or needing technical expertise.

**Common needs:** Understand why an app card is disabled, confirm Wi-Fi and cloud status, restore app/cloud control, or fix Alexa/Google voice control.

## Persona 2 — Support agent

**Goal:** Resolve issues consistently with less repetitive questioning.

**Needs:** Device/product context, affected control channels, customer-reported cloud status from the Sternet Smart app, account type, prior steps/results, approved knowledge source/version and a concise handoff summary.

## Persona 3 — Support manager

**Goal:** Identify recurring complaint types and opportunities to improve product reliability and onboarding.

**Needs:** Issue trends, resolution outcomes, reset/re-pair rate, escalations, repeat contacts and product/model segmentation.

## Journey A — Disabled device card

1. Customer says the Sternet Smart device card is disabled.
2. Assistant asks whether one or multiple devices are affected and whether other devices work.
3. Assistant confirms the relevant 2.4 GHz home Wi-Fi context and asks the customer to check the cloud-connectivity status inside the Sternet Smart app.
4. Assistant records the exact app-displayed status as customer-reported.
5. Assistant guides the customer through removing and re-adding the affected device.
6. If unresolved, assistant confirms the model and retrieves the approved reset/re-pair procedure.
7. Assistant explains the configuration impact and requests confirmation before reset.
8. Assistant records outcomes and escalates if still unresolved.

## Journey B — Alexa voice-control failure

1. Customer reports Alexa cannot control the device, but the Sternet Smart app works.
2. Assistant confirms app control and asks whether the customer uses a registered account or guest login.
3. If guest login, assistant explains the registered-account requirement and offers an approved account-support handoff.
4. If registered, assistant asks the customer to check cloud-connectivity status inside the Sternet Smart app.
5. Assistant records the displayed value as customer-reported.
6. If appropriate, assistant guides removal of the affected device from Alexa and rediscovery.
7. Customer tests voice control; assistant records resolved/not resolved and escalates if needed.

## Journey C — Pairing issue

1. Customer starts adding a Sternet Smart device.
2. Assistant confirms model and explains that 2.4 GHz is essential for pairing and full product capability.
3. Assistant explains that `ST_Smart` is the temporary device hotspot broadcast by the product before pairing, not the home router network.
4. When prompted, customer connects the phone to `ST_Smart`.
5. Customer returns to the app and selects the secured 2.4 GHz home Wi-Fi.
6. Assistant records the outcome and checks for a successful device appearance in the app.

## Experience principles

- Avoid jargon such as “RAG” or “cloud binding” in the customer interface.
- Ask one clear question at a time.
- Explain why a check matters.
- Never ask for passwords.
- Do not make customers repeat steps already recorded.
- Do not treat an AI hypothesis as a confirmed root cause.
- Keep the human support option visible.
