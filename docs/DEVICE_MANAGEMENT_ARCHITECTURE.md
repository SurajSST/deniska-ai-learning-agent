# Device management architecture — ESP32-S3 + ESP32-CAM

## Product decision

ESP32-S3 is the main embedded controller. ESP32-CAM is a separate live camera streamer. PC/backend handles device ownership, speech processing, assistant orchestration, AI providers and text-to-speech. Raspberry Pi 4 and ESP8266 are set aside.

## Device responsibilities

| Component | Responsibility |
|---|---|
| ESP32-S3 | Wi-Fi provisioning, I2S audio, device status and bounded servo control |
| ESP32-CAM | Local live MJPEG stream and explicit single-frame capture |
| INMP441 | Digital microphone input |
| MAX98357A + 3 W speaker | Digital audio output |
| MG996R | Optional controlled dispenser actuator |
| Backend | Authentication, STT/TTS, AI orchestration, learning and reward authorization |

## Security and privacy

- Device tokens are unique and stored in protected device storage.
- AI-provider keys remain on the backend.
- Audio requests are authenticated and bounded.
- Camera stream is LAN-only during development; do not expose publicly without authentication and transport security.
- Capture audio/video only for explicit interactions; do not retain raw media by default.
- Servo commands are authenticated, expiring, bounded and idempotent.

## Compatibility note

Existing API routes and database fields may still contain Pi-era naming. Do not rename or remove them without a migration and compatibility plan. Check actual backend routes before relying on any firmware README endpoint.

## Integration order

1. Verify S3 and camera board pinouts.
2. Validate provisioning and heartbeat against actual backend routes.
3. Implement I2S capture/playback and bounded audio transport.
4. Validate local camera streaming and on-demand vision.
5. Integrate servo only after supply and mechanical safety checks.