#pragma once
#include <esp_camera.h>

void startCameraWebServer(const camera_config_t& config);
void updateCameraPower();
void setCameraRemoteEnabled(bool enabled);
bool cameraRemoteEnabled();
