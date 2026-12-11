#pragma once
#include <esp_camera.h>

bool startCameraWebServer(const camera_config_t& config);
void updateCameraPower();
void setCameraRemoteEnabled(bool enabled);
bool cameraRemoteEnabled();
bool uploadCameraFrame(const char* apiBaseUrl, const char* deviceId,
                       const char* deviceToken, const char* cameraId);
