# ESP32-S3 audio hardware wiring

Status: owner reports the audio-module wiring is connected. The GPIO map below records the wiring plan used for the current bench setup; electrical continuity, microphone capture, and speaker playback still need firmware tests. Do not treat wiring as proof that audio works.

## Main controller

- Board identified by `esptool` on COM8 as ESP32-S3, revision v0.2, 40 MHz crystal.
- Board photo shows the following GPIO labels available: GPIO 4, 5, 6, 15, 16, 17, and 18.
- USB serial interface: FTDI USB Serial Port (COM8), VID:PID 0403:6001.

## INMP441 I2S microphone

| INMP441 pin | ESP32-S3 connection |
| --- | --- |
| SCK / SCLK | GPIO 4 |
| WS / LRCL | GPIO 5 |
| SD / DOUT | GPIO 6 |
| VDD | 3V3 |
| GND | GND |
| L/R | GND (owner confirmed; LEFT I2S slot) |

Use 3.3 V only for the INMP441 supply and logic. The microphone is an I2S input (ESP32-S3 I2S RX).

## MAX98357A I2S amplifier

| MAX98357A pin | ESP32-S3 / supply connection |
| --- | --- |
| BCLK | GPIO 15 |
| LRC / LRCLK / WS | GPIO 16 |
| DIN | GPIO 17 |
| VIN | Regulated supply within the specific breakout board's rated input range (5 V only if the board marking/datasheet permits it) |
| GND | Common GND with ESP32-S3 and amplifier supply |
| SD | Shutdown/enable control, not an I2S clock. Confirm the breakout's default pull state; drive it to the documented enable level (3.3 V logic) before playback if required. Do not leave it floating if the breakout does not provide a defined default. |
| GAIN | Gain configuration. Leave open for the module's documented default gain unless a different level is deliberately selected. |

The final silkscreen label reported for the clock pin was typed as “RC”; the expected MAX98357A pin is normally marked `LRC`, `LRCLK`, or `WS`. Verify the physical label against the breakout before relying on this mapping.

## Speaker

- Speaker positive lead to `SPK+`.
- Speaker negative lead to `SPK-`.
- The speaker output is bridge-tied; neither speaker terminal may be connected to GND.

## I2S direction and firmware settings

- Microphone: I2S RX, mono PCM capture.
- Amplifier: I2S TX, mono playback.
- Planned firmware audio formats are documented in `VOICE_PIPELINE_DESIGN.md`; the device must resample/format output as needed.
- Do not assume the I2S clocks, channel selection, or microphone left/right slot are correct until captured audio is tested.

## Safety and validation checklist

1. Disconnect USB and amplifier power before changing wiring.
2. Confirm the amplifier breakout's VIN rating; do not assume every MAX98357A carrier accepts 5 V.
3. Confirm common ground between ESP32-S3 and amplifier supply.
4. Confirm SD/enable state from the exact breakout documentation.
5. Check there is no short between VIN and GND before powering.
6. Run a microphone-only capture test and verify non-zero, intelligible samples.
7. Run a low-volume speaker test and confirm output only across SPK+ and SPK-.
8. Do not flash firmware until the user approves the upload; compile-only checks are allowed beforehand.

## Current completion boundary

The physical wiring is reported complete by the owner. No successful I2S microphone capture or MAX98357A playback test has yet been recorded. ESP32-S3 firmware and end-to-end cloud voice streaming remain to be implemented and tested.
