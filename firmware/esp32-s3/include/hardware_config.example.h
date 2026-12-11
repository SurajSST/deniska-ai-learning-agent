#pragma once

// Deniska ESP32-S3 I2S wiring.
// INMP441: SCK=GPIO4, WS=GPIO5, SD=GPIO6.
// MAX98357A: BCLK=GPIO15, LRC=GPIO16, DIN=GPIO17.
// Separate I2S controllers keep 16 kHz input and 24 kHz output clocks independent.
// UART bridge: S3 GPIO1 TX -> CAM U0R/GPIO3 RX; S3 GPIO2 RX <- CAM U0T/GPIO1 TX.
// Connect GND between both boards. These UART pins must match the firmware defaults.
// Optional: connect MAX98357A SD_MODE to GPIO7 for hardware amplifier shutdown.
#define DENISKA_I2S_MIC_BCLK_PIN 4
#define DENISKA_I2S_MIC_WS_PIN 5
#define DENISKA_I2S_MIC_DATA_PIN 6
#define DENISKA_I2S_SPK_BCLK_PIN 15
#define DENISKA_I2S_SPK_WS_PIN 16
#define DENISKA_I2S_SPK_DATA_PIN 17
#define DENISKA_I2S_MIC_SAMPLE_RATE 16000
#define DENISKA_I2S_SPK_SAMPLE_RATE 24000

#define DENISKA_CAM_UART_TX_PIN 18
#define DENISKA_CAM_UART_RX_PIN 8
#define DENISKA_I2S_SPK_SD_PIN 7
