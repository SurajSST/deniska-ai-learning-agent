#pragma once
#include <Arduino.h>

namespace DeniskaAudio {
void begin(const char* apiBaseUrl);
void playStartupGreeting();
void update(bool provisioned, const String& deviceToken, bool sessionActive);
const char* microphoneStatus();
const char* speakerStatus();
const char* streamStatus();
// Increments on every WebSocket close or failed connect.
uint32_t disconnectCount();
}
