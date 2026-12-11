# ESP32-S3 MAX98357A speaker test

This is an isolated, speaker-only PlatformIO test. It does not replace or modify the main `firmware/esp32-s3` application or the INMP441 microphone test.

## Wiring

| MAX98357A | ESP32-S3 / connection |
| --- | --- |
| BCLK | GPIO 15 |
| LRC / LRCLK / WS | GPIO 16 |
| DIN | GPIO 17 |
| VIN | Use only the verified supply voltage supported by the exact breakout |
| GND | Common GND |
| SPK+ | Speaker positive |
| SPK- | Speaker negative |

The speaker must connect across SPK+ and SPK- only. Neither speaker terminal connects to GND. Keep the INMP441 wiring unchanged; this test does not initialize the microphone.

Before powering the amplifier, verify the breakout's VIN rating, common ground, and documented SD/shutdown enable state. This test does not control the SD pin; the breakout must already have a defined enabled state. If its SD pin is not safely configured, do not run the playback test until that is resolved.

## Test behavior

- Uses the legacy ESP-IDF I2S TX driver, matching the API used by the isolated microphone test.
- Outputs 16 kHz, 16-bit stereo I2S; the same low-level 440 Hz tone is sent to both slots.
- Does not play automatically at boot. Send `t` in the Serial Monitor for one 1-second tone burst.
- The initial digital amplitude is deliberately low.
- Does not save, upload, or persist audio.
- Does not initialize Wi-Fi, cloud services, microphone, servo, or camera.

Start with the speaker at a low listening level and stop if the module or wiring behaves unexpectedly.

## Build only

From this directory:

```powershell
pio run -e deniska_s3_speaker_test
```

Do not upload/flash until the hardware test is explicitly approved.
