#pragma once

// Copy this file to secrets.h on your own computer.
// secrets.h is ignored by Git and must never be committed.
// Wi-Fi SSID/password and per-device token are provisioned at runtime
// and stored in ESP32 NVS. Only the backend base URL is a build-time setting.

// Render backend URL. Keep this separate from runtime-provisioned Wi-Fi credentials.
// Replace only when the backend host changes; never put router IPs or Wi-Fi secrets here.
#define DENISKA_API_BASE_URL "https://deniska-ai-learning-agent.onrender.com"

