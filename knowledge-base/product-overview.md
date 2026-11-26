# Knowledge Article — Sternet Smart Product Context

- **Article ID:** KB-PRODUCT-001
- **Status:** Draft; applicability requires product-owner review
- **Scope:** General Sternet Smart ecosystem

## Brand and app identity

Sternet Smart is the main customer-facing brand and mobile application name used throughout SmartAssist. Product-series naming should not be presented as a different app, brand or account identity in customer support guidance. Use Sternet Smart naming for the app, customer account and voice-integration guidance.

## Pairing and connectivity essentials

- A 2.4 GHz Wi-Fi connection is essential for pairing and using the products' full capabilities.
- `ST_Smart` is the temporary hotspot broadcast by the device before pairing. It is not the customer's home Wi-Fi network.
- During setup, the phone may temporarily connect to `ST_Smart` when prompted. The customer then selects the 2.4 GHz home Wi-Fi network in the Sternet Smart app.

## Supported control experiences to distinguish

1. Sternet Smart app control.
2. Cloud-based device control from anywhere (called remote control in product-owner clarification; not a handheld remote).
3. Alexa voice control.
4. Google Home voice control.

## Account eligibility

Voice control requires a registered Sternet Smart account. Guest login is not eligible for voice control, according to the product owner. Do not request or store account passwords.

## Cloud connectivity status

A cloud-connectivity status feature is currently available inside the Sternet Smart app for customers to view. The confirmed labels are `Connected / Online`, `Disconnected / Offline (Cloud Unreachable)`, `Local / LAN Only`, and `Reconnecting / Queued`. SmartAssist should ask customers to report the exact displayed label and preserve it as customer-reported. Technical semantics, status scope (device/account) and refresh behavior still require product/engineering validation; the assistant must use conservative branches and must not over-interpret the labels.
