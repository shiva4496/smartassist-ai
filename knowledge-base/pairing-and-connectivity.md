# Knowledge Article — General Pairing and Wi-Fi Conditions

- **Article ID:** KB-PAIR-001
- **Source:** Supplied Sternet Smart general pairing guide and product-owner clarification
- **Status:** Draft; validate exact steps and reset instructions by product model

## Essential network requirements

- A **2.4 GHz Wi-Fi connection is essential** for pairing and using the products' full capabilities.
- The customer's home Wi-Fi network is the network the device joins for normal operation.
- The guide specifies WPA/WPA2 password encryption; open networks are not supported.
- Do not ask the customer to disclose the home Wi-Fi password in chat.

## Understand the two Wi-Fi networks in setup

### 1. Temporary `ST_Smart` device hotspot

`ST_Smart` is a temporary Wi-Fi hotspot broadcast by the Sternet Smart device before pairing. It is **not** the customer's home router network and is not the 2.4 GHz home network to be used for normal operation.

During the pairing flow, the phone may be prompted to connect to this temporary device hotspot so the app can configure the device.

### 2. Customer's 2.4 GHz home Wi-Fi

After the temporary setup connection, the customer selects the secured 2.4 GHz home Wi-Fi network in the Sternet Smart app. This is the network the device needs for normal connectivity and full product capabilities.

## Documented general setup sequence

1. Install the Sternet Smart application.
2. Register a Sternet Smart account or log in to an existing account.
3. Select the plus icon or Add Device.
4. Ensure the device is powered on and in the blinking/pairing state. If it is not, use only the reset/pairing instructions approved for the exact product model.
5. Grant the app the required permissions and allow the phone to connect to the device's temporary `ST_Smart` hotspot when prompted.
6. Return to the Sternet Smart app and select the customer's secured **2.4 GHz home Wi-Fi** network.
7. Enter the home Wi-Fi password directly in the app; SmartAssist must never ask the customer to disclose it in chat.
8. Wait for the device to complete configuration (the supplied guide says up to approximately 45 seconds).
9. Name the device and confirm it appears in the smart-light dashboard.

## Additional conditions in the supplied general pairing guide

- Only one unpaired device should be powered on at a time during the described pairing flow.
- The guide recommends a distance no greater than 4 metres between device and home Wi-Fi during pairing.
- It describes a signal threshold as greater than `-60 dB`; the unit and threshold wording should be technically verified before SmartAssist repeats it to customers.
- The guide says mobile data should be turned off during the described pairing process and location permission should be granted.

## AI response rules

- Always distinguish the temporary `ST_Smart` device hotspot from the customer's 2.4 GHz home Wi-Fi.
- Explain that 2.4 GHz is essential for pairing and full capabilities.
- Do not imply that connecting the phone to `ST_Smart` completes home-network configuration.
- Use this article only when applicable to the customer's product/model; confirm model applicability before model-specific reset instructions.
- Do not claim a customer's device is cloud-connected just because home internet works.
