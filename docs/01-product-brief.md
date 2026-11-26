# Product Brief — SmartAssist AI

## 1. Product summary

SmartAssist AI is a proposed AI-powered diagnostic and customer-support copilot for the Sternet Smart lighting ecosystem. It identifies the affected control channel, asks targeted questions, checks customer-reported cloud status from the Sternet Smart app, retrieves approved product instructions and guides customers through a safe, progressive troubleshooting flow.

## 2. Problem statement

Customers may be unable to control a device from the Sternet Smart app, may lose cloud-based remote control from outside the home, or may find that Alexa/Google voice commands fail. A working home internet connection does not by itself prove that an individual device is connected to the cloud or correctly associated with an account or third-party voice assistant.

Historical support experience shows two important patterns:

- Disabled device-card/app-control complaints were commonly handled by checking Wi-Fi, removing and re-adding the device, and resetting/re-pairing if the problem persisted.
- Voice-control complaints often occurred while app control still worked. Voice control requires a registered Sternet Smart account; guest login is not eligible. The customer's cloud-connectivity status can currently be viewed inside the Sternet Smart app.

## 3. Product opportunity

Create one support experience that:

- separates Sternet Smart app control, cloud-based remote control, Alexa and Google Home issues;
- correctly explains that 2.4 GHz Wi-Fi is essential for pairing and full product capability;
- distinguishes the temporary `ST_Smart` device hotspot from the customer's 2.4 GHz home Wi-Fi;
- uses the cloud-connectivity status displayed inside the Sternet Smart app as a diagnostic input;
- applies the historical app-control recovery sequence in the correct order;
- verifies registered-account eligibility before voice troubleshooting;
- uses model-appropriate instructions from approved documentation;
- records what has already been checked and attempted.

## 4. Target users

### Customer
A Sternet Smart user who has a device-control or voice-control issue and wants clear instructions without repeating information to support.

### Support agent
A support representative who needs structured diagnostic information, approved instructions and a clear record of attempted actions. The agent may help interpret the in-app cloud status when the customer cannot do so.

### Support manager
A manager who wants to identify recurring complaint categories, resolution bottlenecks, product-specific issues and opportunities to improve product reliability or onboarding.

## 5. Primary jobs to be done

- “Help me understand why this specific device is not responding in the app.”
- “Help me restore cloud-based control when I am away from home.”
- “Help me get Alexa or Google voice control working when app control still works.”
- “Explain the difference between the temporary device hotspot and my home Wi-Fi during pairing.”
- “Give the support agent a clear summary so I do not have to repeat troubleshooting steps.”

## 6. Product principles

1. Diagnose before prescribing.
2. Separate symptoms from confirmed root causes.
3. Ask only questions that change the next diagnostic action.
4. Prefer less disruptive steps before reset/re-pair.
5. Use approved, model-specific source material.
6. Treat the cloud status shown in the app as customer-reported unless SmartAssist has a verified integration.
7. Escalate uncertainty rather than presenting guesses as facts.

## 7. Initial scope

### MVP
- Intent and control-channel identification.
- Device and product context capture.
- Pairing education: 2.4 GHz home Wi-Fi requirement and temporary `ST_Smart` device hotspot role.
- In-app cloud-status check: ask the customer to read/report the displayed status.
- Historical app-control workflow: check Wi-Fi/cloud status, remove/re-add, then approved reset/re-pair if unresolved.
- Registered-account eligibility check for voice control.
- Alexa remove-and-rediscover workflow.
- Google Home linking and recovery workflow, with exact removal/rediscovery steps validation-gated.
- Conversation history and ticket summary.
- Grounded knowledge retrieval and evaluation logging.

### Out of scope for initial MVP
- Directly changing device settings or controlling hardware.
- Reading the Sternet Smart app status automatically without an authorized integration.
- Automatically resetting, deleting or re-pairing devices.
- Storing customer passwords or Wi-Fi credentials.
- Diagnosing electrical faults or instructing users to open hardware.
- Claiming guaranteed resolution.

## 8. Product success hypothesis

If SmartAssist identifies the failing control path and follows verified workflows, then customers and agents should spend less time on repetitive triage, perform fewer unnecessary resets, and provide better-structured escalations. This is a hypothesis to test; no operational improvement has yet been measured.
