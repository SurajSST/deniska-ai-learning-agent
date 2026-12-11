#pragma once

// Copy this file to secrets.h on your own computer.
// secrets.h is ignored by Git and must never be committed.
// Wi-Fi SSID/password and per-device token are provisioned at runtime
// and stored in ESP32 NVS. Only the backend base URL is a build-time setting.

// Render backend URL. Keep this separate from runtime-provisioned Wi-Fi credentials.
// Replace only when the backend host changes; never put router IPs or Wi-Fi secrets here.
#define DENISKA_API_BASE_URL "https://deniska-ai-learning-agent.onrender.com"


// Optional account-free voice. Set this to the backend's DEVICE_API_TOKEN (Render env)
// to let an unpaired board start voice with the BOOT button. Anyone who reads this
// board's flash can use this key, and all such boards share one daily voice budget.
// #define DENISKA_SHARED_DEVICE_TOKEN "same value as DEVICE_API_TOKEN in Render"
