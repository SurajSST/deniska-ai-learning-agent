# ESP32-S3 Bluetooth and Wi-Fi provisioning

## Status

The development implementation now targets the ESP32-S3 controller. The signed-in Device Setup page discovers the board using Web Bluetooth, requests a short-lived account pairing authorization, and sends that authorization plus Wi-Fi credentials directly to the ESP32-S3 over an encrypted, bonded BLE GATT write.

This flow has automated backend coverage. Physical pairing, browser compatibility, Wi-Fi association, and end-to-end device heartbeat still require verification with the actual ESP32-S3 board.

## First-boot flow

1. Power the ESP32-S3. With no saved Wi-Fi network, it advertises as `Deniska-S3-SETUP`.
2. Open the Deniska Device Setup page over HTTPS in a Web Bluetooth-capable Chromium browser and sign in.
3. Enter the router SSID and password, then select **Find ESP32-S3 with Bluetooth**.
4. The browser connects to the BLE service and requests a short-lived, single-use account pairing authorization from the authenticated backend.
5. The browser writes the authorization and Wi-Fi details to the encrypted GATT characteristic. Wi-Fi credentials remain in page memory only and are cleared from the password field after the write.
6. The ESP32-S3 stores the network settings in NVS, joins the router, and exchanges the one-time authorization with the backend over HTTP(S) according to the configured API base URL.
7. The ESP32-S3 stores its device token in NVS and sends periodic authenticated heartbeats. The Device Setup page displays online state, firmware version, and Wi-Fi signal strength.

## BLE contract

- Advertised name: `Deniska-S3-SETUP`
- Service UUID: `6d8f0001-6f2a-4d9b-a4c1-64656e69736b`
- Wi-Fi/account configuration characteristic UUID: `6d8f0002-6f2a-4d9b-a4c1-64656e69736b`
- Characteristic permission: `WRITE_ENC`; unencrypted writes are rejected by the BLE stack.
- Pairing configuration: bonding and LE Secure Connections enabled.
- The current board configuration does not enable MITM/passkey authentication because no verified passkey display/input interface has been configured. Encryption protects the BLE link against passive interception, but Just Works pairing does not authenticate the peer against an active MITM. Pair only with the intended board while physically nearby.
- Payload: UTF-8 JSON containing `device_id`, `pairing_code`, `ssid`, and `password`; maximum accepted payload is 512 bytes.
- The backend pairing authorization is short-lived, single-use, and account-bound. It is not displayed in the UI or written to browser storage.

## Wi-Fi and local fallback

The ESP32-S3 stores the SSID and password in its Preferences/NVS namespace so it can reconnect after reboot. The firmware does not print credential values to Serial logs and does not send Wi-Fi credentials to the backend.

If initial BLE provisioning does not complete within the configured BLE window, firmware starts its temporary `DENISKA-SETUP` Wi-Fi access point and a local setup page. This is a device-local fallback, not the primary web-app setup flow.

## Browser requirements

- The Device Setup page must be served from HTTPS (or localhost for local development).
- Use a compatible Chromium-based browser with Web Bluetooth enabled.
- Bluetooth permission must be granted by the user; the page cannot silently scan or pair.
- Keep the board powered and nearby until Wi-Fi registration completes.

## Security and privacy

- Wi-Fi credentials are sent directly from the browser to the ESP32-S3 over the encrypted BLE characteristic; they are not sent to the backend.
- Do not log or display Wi-Fi passwords, pairing codes, or device tokens.
- The device token is stored only on the ESP32-S3 and its hash is stored by the backend.
- Revoke a linked device from the account page to invalidate its device token.
- Camera and microphone streams are not part of provisioning and must not be captured or retained as a side effect of setup.
- The API base URL must point to a reachable backend. Use HTTPS for internet-hosted deployments; do not expose development HTTP endpoints publicly.

## Remaining hardware verification

1. Build and flash `firmware/esp32-s3` on the actual ESP32-S3.
2. Confirm the board advertises as `Deniska-S3-SETUP`.
3. Test Web Bluetooth discovery and encrypted pairing on the target browser.
4. Verify the router accepts the credentials and the board receives an IP address.
5. Verify backend claim, token storage, and heartbeat from the Device Setup page.
6. Test reconnect after reboot and credential replacement.
7. Add authenticated command/acknowledgement endpoints before exposing remote speaker, microphone, camera, or actuator controls in the UI.


## Live audio, camera, and hardware status contract

The paired ESP32-S3 is the owner/controller identity. Its one-time claim returns a device token; keep that token private in device NVS. The companion ESP32-CAM uses the same owner device ID and token, configured locally on the camera board. Do not commit either token or Wi-Fi credentials.

### Audio

- WebSocket: `/api/v1/voice/live`
- Device authentication: `X-Device-Token` header containing the paired ESP32-S3 device token.
- Input: binary PCM signed 16-bit little-endian, mono, 16 kHz, in chunks no larger than 8192 bytes.
- Output: binary PCM signed 16-bit little-endian, mono, 24 kHz; JSON control messages indicate session readiness, interruption, and limits.
- The server's native speech provider is disabled by default. Live AI audio must remain disabled until an actually free, no-billing provider configuration is verified; never enable a paid API or billing to make this work.

### Camera

- ESP32-CAM posts one JPEG at a time to `/api/v1/device/camera/live-frame`.
- Headers: `Content-Type: image/jpeg`, `X-Device-ID: <paired ESP32-S3 device UUID>`, `X-Device-Token: <paired device token>`, and optional `X-Camera-ID`.
- The server retains only the latest frame in process RAM for live relay. It does not write frames to disk, database, logs, or object storage.
- Existing MJPEG viewer: `/api/v1/admin/camera/live/<paired-device-uuid>` (admin session required). This is a live relay, not a recording endpoint.

### Device health

The authenticated `/api/v1/device/owned/heartbeat` accepts optional status fields:
`microphone_status`, `speaker_status`, `camera_status`, and `audio_stream_status`.
The student device listing returns these under `hardware_status`. Status values are constrained enums; no audio/video payload is included in health reports.

### Privacy and operational limits

- Start streaming only after the learner explicitly starts a session; stop capture and transmission when the session ends.
- The camera relay is volatile and single-process. Multi-worker/serverless deployment needs a shared transient relay before it can guarantee that ingest and viewer requests reach the same process.
- Use WSS/HTTPS with certificate validation for internet deployments. Plain WS/HTTP is for trusted local-network development only.
- The ESP32-CAM must be provisioned with the paired S3 device UUID and token through a local, trusted setup process. Do not reuse the global legacy device API token.
- End-to-end hardware validation is still required: mic capture, server round-trip, speaker playback, camera frame relay, and dashboard health.


### Frontend-controlled voice session

- The Device Setup page exposes **Start live session** and **Stop live session** for a claimed ESP32-S3.
- Student control endpoint: `POST /api/v1/student/devices/<device-id>/session` with `{"active": true|false}` and the signed-in session's CSRF header.
- Device poll endpoint: `GET /api/v1/device/owned/session-state` with `X-Device-Token`. The firmware checks this state before it reads/sends microphone samples.
- The INMP441 input clock/data pins are GPIO4 (SCK), GPIO5 (WS), and GPIO6 (SD). The MAX98357A output uses GPIO15 (BCLK), GPIO16 (LRC), and GPIO17 (DIN). The firmware uses separate I2S controllers for 16 kHz input and 24 kHz output.
- Local-network development uses `ws://` only on a trusted LAN. For `wss://`, the ESP32-S3 local secrets file must contain a verified server TLS fingerprint. The camera uploader uses a trusted CA certificate macro for HTTPS.

The ESP32-S3 firmware build and backend tests are automated. They prove compilation and API behavior, not the physical microphone, speaker, router, or camera operation. The ESP32-CAM direct uploader also still needs its parent ESP32-S3 device UUID and paired device token supplied through a secure camera-provisioning handoff; the example secrets file is a local template, not a working credential source.
