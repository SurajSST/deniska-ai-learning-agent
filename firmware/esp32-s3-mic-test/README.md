# ESP32-S3 INMP441 microphone test

This is an isolated, microphone-only PlatformIO test. It does not replace or modify the main `firmware/esp32-s3` application.

## Wiring

| INMP441 | ESP32-S3 |
| --- | --- |
| SCK / SCLK | GPIO 4 |
| WS / LRCL | GPIO 5 |
| SD / DOUT | GPIO 6 |
| VDD | 3V3 |
| GND | GND |
| L/R | GND (LEFT I2S slot) |

## Test behavior

- Captures I2S at 16 kHz using 32-bit stereo slots.
- Reads the LEFT slot because L/R is tied to GND.
- Prints peak and RMS levels to Serial Monitor at 115200 baud.
- Does not save, upload, or persist microphone audio.
- Does not initialize the MAX98357A, speaker, servo, Wi-Fi, or cloud services.

## Build only

From this directory:

```powershell
pio run -e deniska_s3_mic_test
```

Do not upload/flash until the hardware test is explicitly approved.
