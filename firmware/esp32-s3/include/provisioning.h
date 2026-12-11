#pragma once
#include <Arduino.h>
#include <ArduinoJson.h>

namespace DeniskaProvisioning {
void begin(const char* apiBaseUrl);
void update();
bool ready();
// Wi-Fi up and clock synced (HTTPS usable), whether or not the board is paired.
bool online();
const String& deviceId();
const String& deviceToken();
const String& wifiSsid();
const String& wifiPassword();
// Lets the main sketch add audio/voice/camera details to the setup page's /status.
using StatusExtras = void (*)(JsonObject status);
void setStatusExtras(StatusExtras fill);
// Lets the status page's Start/Stop talking button control voice. Returns the new state.
using VoiceControl = bool (*)(bool start);
void setVoiceControl(VoiceControl control);
}
