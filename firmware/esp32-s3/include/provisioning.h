#pragma once
#include <Arduino.h>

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
}
