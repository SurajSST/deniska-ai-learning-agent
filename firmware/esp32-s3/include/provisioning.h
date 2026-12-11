#pragma once
#include <Arduino.h>

namespace DeniskaProvisioning {
void begin(const char* apiBaseUrl);
void update();
bool ready();
const String& deviceId();
const String& deviceToken();
const String& wifiSsid();
const String& wifiPassword();
}
