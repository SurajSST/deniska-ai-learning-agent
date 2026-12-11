# Deniska audio hardware inventory

Last updated: 2026-12-07.

## Active components

| Component | Role | Interface |
|---|---|---|
| INMP441 | Digital microphone | I2S RX, 3.3 V |
| MAX98357A | Digital audio amplifier | I2S TX, regulated supply per breakout (5 V planned) |
| 3 W speaker | Audio output | MAX98357A SPK+ and SPK- only |

ESP32-S3 is the active audio controller. Raspberry Pi, MAX9814 and LM386 are not part of the current audio path.

## Microphone input

INMP441 VDD -> S3 3V3; GND -> S3 GND; SCK/BCLK -> selected I2S BCLK; WS/LRCL -> selected I2S WS; SD -> selected S3 I2S data-in; L/R -> channel select according to the exact breakout documentation.

INMP441 is digital I2S. Do not use analogRead or an ADC microphone path. Do not power the microphone from 5 V.

## Speaker output

MAX98357A VIN -> regulated supply within the breakout rating (5 V planned); GND -> common signal ground; BCLK and LRC/WS -> shared clocks when compatible full-duplex mode is configured; DIN -> separate S3 I2S data-out. Speaker connects across SPK+ and SPK- only; neither output is GND.

Start at low digital volume and check for clipping. A 3 W speaker rating does not guarantee 3 W output for every supply and speaker impedance.

## Privacy and testing

Capture only after deliberate user activation. Bound clip duration and payload size. Keep buffers in RAM and do not save raw recordings by default. Test microphone and speaker separately before full-duplex operation. Do not log audio, device tokens or provider credentials.