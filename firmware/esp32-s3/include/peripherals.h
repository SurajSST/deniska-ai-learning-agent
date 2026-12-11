#pragma once

namespace DeniskaPeripherals {
void begin();
void update();
void setStatus(const char* line1, const char* line2 = "");
bool setServoAngle(int angle);
bool startRewardDispense();
bool isRewardDispensing();
}
