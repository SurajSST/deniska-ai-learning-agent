# Deniska hardware wiring plan

Last updated: 2026-12-07. This is a staged wiring plan, not confirmation that any connection has been physically tested. **Do not wire GPIO signals until the exact ESP32-S3 carrier-board header/pinout is confirmed.**

## 1. Active boards and modules

- ESP32-S3 development board: main controller (YD-ESP-32 2022-V1.3 / ESP32-S3-WROOM-1-N16R8).
- INMP441: digital I²S microphone.
- MAX98357A: I²S speaker amplifier.
- 3 W speaker: audio output.
- ESP32-CAM: separate live camera streamer.
- MG996R: optional reward/dispenser servo.

Raspberry Pi 4 and ESP8266 are set aside and are not in the active wiring plan.

## 2. INMP441 microphone

| INMP441 pin | Connect to | Notes |
|---|---|---|
| VDD | ESP32-S3 3V3 | Never 5 V |
| GND | ESP32-S3 GND | Common ground |
| SCK / BCLK | Selected S3 I²S BCLK GPIO | Shared clock candidate with MAX98357A |
| WS / LRCL | Selected S3 I²S WS GPIO | Shared word-select clock candidate |
| SD | Selected S3 I²S data-in GPIO | Microphone data flows into S3 |
| L/R | GND or 3V3, per module documentation | Select one channel; verify the breakout's labeling |

## 3. MAX98357A amplifier and speaker

| MAX98357A pin | Connect to | Notes |
|---|---|---|
| VIN | Regulated 5 V supply | Confirm the exact breakout's allowed input range |
| GND | ESP32-S3 GND and supply GND | Shared signal reference |
| BCLK / BCK | Same selected S3 I²S BCLK GPIO as INMP441 | Shared clock |
| LRC / LRCLK / WS | Same selected S3 I²S WS GPIO as INMP441 | Shared clock |
| DIN | Selected S3 I²S data-out GPIO | Separate from microphone SD |
| SPK+ | Speaker positive terminal | Amplifier output |
| SPK− | Speaker other terminal | Never connect to GND |

Do not power the amplifier from the ESP32-S3 3V3 pin. Begin playback at low digital volume. The 3 W speaker rating does not mean the amplifier can safely deliver 3 W under every supply/load combination.

## 4. I²S topology

The microphone and amplifier can share BCLK and WS when the selected ESP32-S3 I²S controller is configured for compatible full-duplex clocking. The data paths are separate:
- INMP441 SD -> ESP32-S3 I²S RX.
- ESP32-S3 I²S TX -> MAX98357A DIN.

Final GPIO numbers are intentionally unassigned. Confirm the board's actual front/back header labels and reserve USB, flash, PSRAM, strapping and other board-specific pins. Do not reuse GPIO numbers from a different ESP32-S3 DevKit.

## 5. ESP32-CAM

ESP32-CAM remains a separate board and runs its own camera firmware. It joins the trusted Wi-Fi network and serves a live MJPEG stream. The exact camera sensor and board revision must be confirmed against the actual camera flex/board markings and the firmware's supported pin map. Do not assume all ESP32-CAM boards use the same camera pins. Use a stable USB-to-serial programmer and adequate regulated power; avoid powering the camera board and S3 from an overloaded USB port during camera tests.

## 6. MG996R servo

| Servo lead | Connection |
|---|---|
| Red | Separate regulated 5–6 V servo supply positive |
| Brown / black | Servo supply GND |
| Orange / yellow | Verified ESP32-S3 PWM GPIO |

Connect servo supply GND to ESP32-S3 GND for signal reference. Do not power the servo from the S3 3V3 pin or a GPIO. Select the supply based on the actual MG996R rating and peak/stall current; use a supply with suitable current margin, wiring and protection. Add local bulk decoupling and a manual cutoff. Keep servo power wiring separate from microphone/I²S wiring as much as practical.

Keep the servo disabled until the exact PWM GPIO, supply, polarity and safe mechanical range have been verified. Calibrate with the linkage disconnected and no load. Use hard mechanical travel stops and keep fingers clear during supervised tests.

## 7. Grounding and power sequence

- All signal modules need a common reference ground with the ESP32-S3.
- Do not connect 5 V to INMP441 or ESP32-S3 GPIO.
- Do not connect MAX98357A speaker terminals to system ground.
- Use separate regulated power branches for the S3, amplifier and servo as required by their current draw; join grounds at a suitable common point.
- Do not connect a raw battery or solar panel directly to any module.
- Check polarity and voltage with a multimeter before connecting modules.

## 8. Staged bring-up checklist

1. [ ] Photograph the ESP32-S3 board front and back; identify the exact carrier/header pinout.
2. [ ] Confirm INMP441 breakout pin labels and supply voltage.
3. [ ] Confirm MAX98357A breakout pin labels and supply range.
4. [ ] Select non-reserved I²S BCLK, WS, DIN and SD GPIOs from the verified board pinout.
5. [ ] Test microphone capture alone at low gain/short duration.
6. [ ] Test amplifier and speaker output alone at low volume.
7. [ ] Test full-duplex I²S only after RX and TX work independently.
8. [ ] Verify ESP32-CAM sensor/pin map and local live stream separately.
9. [ ] Verify servo supply and PWM output with the linkage disconnected.
10. [ ] Integrate voice, camera and servo with backend only after separate tests pass.
