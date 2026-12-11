#include <Arduino.h>
#include <WiFi.h>
#include <esp_camera.h>

#include "camera_pins.h"
#include "camera_stream.h"
#include <ArduinoJson.h>

static String wifiSsid;
static String wifiPassword;
static String apiBaseUrl;
static String ownerDeviceId;
static String ownerDeviceToken;
static String cameraId = "deniska-cam";
static unsigned long lastWifiRetryAt = 0;
static unsigned long lastFrameUploadAt = 0;
static bool lastServerUploadOk = false;
static bool cameraHttpServerStarted = false;
static unsigned long lastHttpStartAttemptAt = 0;
static camera_config_t cameraConfig = {};
static char uartLine[768];
static size_t uartLineLength = 0;

static void sendCameraReport(const char* type, const char* status) {
    JsonDocument report;
    report["type"] = type;
    report["status"] = status;
    report["wifi_connected"] = WiFi.status() == WL_CONNECTED;
    if (WiFi.status() == WL_CONNECTED) report["ip"] = WiFi.localIP().toString();
    report["camera_enabled"] = cameraRemoteEnabled();
    report["server_connected"] = lastServerUploadOk;
    String line;
    serializeJson(report, line);
    Serial.println(line);
}

static void beginWiFiConnection() {
    if (wifiSsid.isEmpty()) return;
    WiFi.mode(WIFI_STA);
    WiFi.setSleep(true);
    WiFi.setAutoReconnect(true);
    WiFi.begin(wifiSsid.c_str(), wifiPassword.c_str());
    lastWifiRetryAt = millis();
    Serial.println("Camera joining the Wi-Fi network supplied by ESP32-S3.");
}

static void handleCameraUart() {
    // ESP32-CAM U0R/U0T are UART0 GPIO3/GPIO1. Debug text shares TX with
    // camera status JSON; the S3 parser safely ignores non-JSON lines.
    while (Serial.available() > 0) {
        const char ch = static_cast<char>(Serial.read());
        if (ch == '\r') continue;
        if (ch == '\n') {
            uartLine[uartLineLength] = '\0';
            if (uartLineLength > 0) {
                JsonDocument doc;
                if (!deserializeJson(doc, uartLine)) {
                    const String type = doc["type"] | "";
                    const String newSsid = doc["ssid"] | "";
                    const String newPassword = doc["password"] | "";
                    const String newApiBaseUrl = doc["api_base_url"] | "";
                    const String newDeviceId = doc["device_id"] | "";
                    const String newDeviceToken = doc["device_token"] | "";
                    const String newCameraId = doc["camera_id"] | "";
                    if (type == "wifi_config" && !newSsid.isEmpty()) {
                        if (newSsid != wifiSsid || newPassword != wifiPassword) {
                            wifiSsid = newSsid;
                            wifiPassword = newPassword;
                            beginWiFiConnection();
                        } else if (WiFi.status() != WL_CONNECTED &&
                                   millis() - lastWifiRetryAt >= 10000) {
                            beginWiFiConnection();
                        }
                        if (!newApiBaseUrl.isEmpty()) apiBaseUrl = newApiBaseUrl;
                        if (!newDeviceId.isEmpty()) ownerDeviceId = newDeviceId;
                        if (!newDeviceToken.isEmpty()) ownerDeviceToken = newDeviceToken;
                        if (!newCameraId.isEmpty()) cameraId = newCameraId;
                    } else if (type == "camera_command") {
                        const String command = doc["command"] | "";
                        if (command == "camera_start") {
                            const bool credentialsReady = !apiBaseUrl.isEmpty() &&
                                !ownerDeviceId.isEmpty() && !ownerDeviceToken.isEmpty();
                            setCameraRemoteEnabled(credentialsReady);
                            lastServerUploadOk = false;
                            sendCameraReport("camera_ack", credentialsReady ? "enabled" : "error");
                        } else if (command == "camera_stop") {
                            setCameraRemoteEnabled(false);
                            lastServerUploadOk = false;
                            sendCameraReport("camera_ack", "disabled");
                        } else if (command == "camera_status") {
                            sendCameraReport("camera_status", cameraRemoteEnabled() ? "enabled" : "disabled");
                        }
                    }
                }
            }
            uartLineLength = 0;
        } else if (uartLineLength < sizeof(uartLine) - 1) {
            uartLine[uartLineLength++] = ch;
        } else {
            uartLineLength = 0;
            Serial.println("Camera UART message too long; discarded.");
        }
    }
}


void setup() {
    Serial.begin(115200);
    // Use the board's labeled U0R/U0T programming UART for the S3 link.
    delay(500);
    Serial.println("\nDeniska ESP32-CAM UART Wi-Fi client");
    Serial.println("Waiting for Wi-Fi credentials from ESP32-S3 on U0R/U0T; HTTP starts after Wi-Fi connects.");

    cameraConfig.ledc_channel = LEDC_CHANNEL_0;
    cameraConfig.ledc_timer = LEDC_TIMER_0;
    cameraConfig.pin_d0 = DENISKA_CAM_PIN_D0;
    cameraConfig.pin_d1 = DENISKA_CAM_PIN_D1;
    cameraConfig.pin_d2 = DENISKA_CAM_PIN_D2;
    cameraConfig.pin_d3 = DENISKA_CAM_PIN_D3;
    cameraConfig.pin_d4 = DENISKA_CAM_PIN_D4;
    cameraConfig.pin_d5 = DENISKA_CAM_PIN_D5;
    cameraConfig.pin_d6 = DENISKA_CAM_PIN_D6;
    cameraConfig.pin_d7 = DENISKA_CAM_PIN_D7;
    cameraConfig.pin_xclk = DENISKA_CAM_PIN_XCLK;
    cameraConfig.pin_pclk = DENISKA_CAM_PIN_PCLK;
    cameraConfig.pin_vsync = DENISKA_CAM_PIN_VSYNC;
    cameraConfig.pin_href = DENISKA_CAM_PIN_HREF;
    cameraConfig.pin_sccb_sda = DENISKA_CAM_PIN_SIOD;
    cameraConfig.pin_sccb_scl = DENISKA_CAM_PIN_SIOC;
    cameraConfig.pin_pwdn = DENISKA_CAM_PIN_PWDN;
    cameraConfig.pin_reset = DENISKA_CAM_PIN_RESET;
    cameraConfig.xclk_freq_hz = 20000000;
    cameraConfig.pixel_format = PIXFORMAT_JPEG;
    cameraConfig.frame_size = FRAMESIZE_VGA;
    cameraConfig.jpeg_quality = 14;
    cameraConfig.fb_count = 2;
    cameraConfig.grab_mode = CAMERA_GRAB_LATEST;
    cameraConfig.fb_location = psramFound() ? CAMERA_FB_IN_PSRAM : CAMERA_FB_IN_DRAM;
}

void loop() {
    handleCameraUart();

    if (!wifiSsid.isEmpty() && WiFi.status() != WL_CONNECTED &&
        millis() - lastWifiRetryAt >= 10000) {
        Serial.println("Camera Wi-Fi disconnected; retrying saved S3-provided credentials.");
        beginWiFiConnection();
    }

    static bool wasConnected = false;
    const bool connected = WiFi.status() == WL_CONNECTED;
    if (connected && !cameraHttpServerStarted &&
        (lastHttpStartAttemptAt == 0 || millis() - lastHttpStartAttemptAt >= 10000)) {
        lastHttpStartAttemptAt = millis();
        cameraHttpServerStarted = startCameraWebServer(cameraConfig);
    }
    if (connected && !wasConnected) {
        Serial.print("Camera IP: ");
        Serial.println(WiFi.localIP());
    }
    wasConnected = connected;
    static unsigned long lastReportAt = 0;
    if (millis() - lastReportAt >= 15000) {
        lastReportAt = millis();
        sendCameraReport("camera_status", cameraRemoteEnabled() ? "enabled" : "disabled");
    }

    if (cameraRemoteEnabled() && WiFi.status() == WL_CONNECTED &&
        millis() - lastFrameUploadAt >= 1000) {
        lastFrameUploadAt = millis();
        lastServerUploadOk = uploadCameraFrame(
            apiBaseUrl.c_str(), ownerDeviceId.c_str(), ownerDeviceToken.c_str(), cameraId.c_str());
    }

    updateCameraPower();
    delay(10);
}
