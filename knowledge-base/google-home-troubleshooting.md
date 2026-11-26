# Knowledge Article — Google Home Voice Control Troubleshooting

- **Article ID:** KB-VOICE-GOOGLE-001
- **Source:** Supplied Sternet Smart Google Home guide and product-owner clarification
- **Status:** Draft; validate current integration listing and exact recovery steps before automating

## Preconditions

- Device is paired and, when diagnosing a voice-only complaint, works through the Sternet Smart app.
- Customer uses a registered Sternet Smart account. Guest login is not eligible for voice control.
- Customer has Google Home installed and configured.

## Documented linking flow

The supplied Google Home guide describes this general sequence. Customer-facing naming is normalized to Sternet Smart:

1. Install/open Google Home and sign in.
2. Tap the plus (`+`) icon.
3. Select **Set up Device**.
4. Select **Works with Google**.
5. Search for the Sternet Smart integration.
6. Sign in/link using the customer's Sternet Smart account credentials. SmartAssist must never ask the customer to share those credentials in chat.
7. Confirm that the customer's connected Sternet Smart devices appear in Google Home.
8. Test a basic voice command.

Current screen labels and the exact integration listing shown in Google Home should be checked before publication, as application interfaces can change.

## Product-owner clarification

The product owner confirms that the Google Home recovery process is similar in purpose to Alexa troubleshooting but the exact steps differ. Do not copy Alexa's device removal and rediscovery sequence into Google Home instructions without validation.

## Diagnostic questions

- Does the device work in the Sternet Smart app?
- Is the customer using a registered Sternet Smart account or guest login?
- What cloud-connectivity status does the Sternet Smart app show?
- Does the device appear in Google Home?
- Does Google Home show unavailable, fail discovery, or accept the voice command without controlling the light?
- Are other Sternet Smart devices affected?

## Interim workflow

1. Verify registered Sternet Smart account eligibility.
2. Ask the customer to check and report the cloud-connectivity status in the Sternet Smart app.
3. Capture Google Home device visibility and exact error/command behavior.
4. Follow the documented Sternet Smart linking sequence where applicable.
5. Use the separate Google Home remove/relink/rediscovery recovery procedure only after product/engineering validates it.
6. If the exact recovery steps are not approved or the issue remains unresolved, escalate rather than reusing Alexa instructions.

## Required validation before full automation

- current Sternet Smart integration listing and exact display name;
- current account authorization/linking model;
- Google Home-specific remove/relink/rediscovery procedure;
- app and product versions for which the procedure applies.
