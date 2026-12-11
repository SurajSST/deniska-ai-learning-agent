# ESP32-S3 hardware identification and validation

Last verified: 2026-11-18. This document records chip identification only; external peripherals have not yet been electrically tested.

## Board identification reported

- Carrier/development board marking: YD-ESP-32 2022-V1.3.
- Module shield marking: ESP32-S3-WROOM-1-N16R8.
- Chip identification reported 16 MB flash and 8 MB embedded PSRAM.
- ESP32-S3, dual core + LP core, 240 MHz, 40 MHz crystal.
- Chip revision reported as v0.2.

## USB and serial observations

- Normal CDC interface was observed as USB Serial Device (COM5) in one session.
- ROM USB Serial/JTAG download interface was observed as COM6 in one session.
- Windows COM numbers can change after reconnect/reset; re-detect the port before each operation.
- These observations identify the chip and USB interfaces only. They do not confirm GPIO pin mapping or peripheral wiring.

## PlatformIO memory configuration

The firmware target uses qio_opi memory type, QIO flash, OPI PSRAM and a 16 MB partition table to match the reported N16R8 module. A local PlatformIO build and runtime memory test are still required.

## Current active peripherals

- INMP441 digital I2S microphone.
- MAX98357A I2S amplifier and 3 W speaker.
- MG996R servo, disabled until power/GPIO/mechanics are verified.
- ESP32-CAM is a separate board and is not connected to S3 camera GPIO.

## Not yet verified

- Exact YD-ESP-32 2022-V1.3 header GPIO mapping.
- I2S BCLK, WS, microphone SD input and amplifier DIN output pins.
- INMP441 supply and microphone data.
- MAX98357A supply, I2S playback and speaker output.
- MG996R supply, PWM pin and safe mechanical travel.
- Wi-Fi provisioning/heartbeat against the current backend.

## Next safe steps

1. Take clear front and back photos of the S3 carrier board and verify the pin labels.
2. Confirm INMP441 and MAX98357A breakout pin labels and supply ratings.
3. Choose non-reserved GPIOs only after the board header map is confirmed.
4. Build firmware locally before any upload.
5. Test I2S microphone and amplifier independently at low volume.
6. Test servo power and signal with linkage disconnected and no load.

Do not commit secrets.h, Wi-Fi credentials, device tokens or local hardware_config.h. Do not erase flash. Do not flash until the user approves the hardware test.