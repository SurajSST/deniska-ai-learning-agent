#pragma once

// ESP32-CAM no longer stores Wi-Fi credentials or backend tokens.
// The ESP32-S3 sends the Wi-Fi SSID/password over the direct UART link.
// Camera frames are served live from RAM by the local /stream endpoint;
// this firmware does not upload or persist camera frames.
// Keep this file only for compatibility with older local setups.
