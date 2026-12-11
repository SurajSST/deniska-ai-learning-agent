#include <Arduino.h>
#include <WiFi.h>
#include <esp_camera.h>

#include "camera_pins.h"
#include "camera_stream.h"
#include <ArduinoJson.h>

#ifndef DENISKA_CAM_UART_RX_PIN
#define DENISKA_CAM_UART_RX_PIN 13
#endif
#ifndef DENISKA_CAM_UART_TX_PIN
#define DENISKA_CAM_UART_TX_PIN 14
#endif

static String wifiSsid;
static String wifiPassword;
static unsigned long lastWifiRetryAt = 0;
static char uartLine[256];
static size_t uartLineLength = 0;

static void sendCameraReport(const char* type, const char* status) {
    JsonDocument report;
    report["type"] = type;
    report["status"] = status;
    report["wifi_connected"] = WiFi.status() == WL_CONNECTED;
    if (WiFi.status() == WL_CONNECTED) report["ip"] = WiFi.localIP().toString();
    report["camera_enabled"] = cameraRemoteEnabled();
    String line;
    serializeJson(report, line);
    Serial2.println(line);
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
    while (Serial2.available() > 0) {
        const char ch = static_cast<char>(Serial2.read());
        if (ch == '\r') continue;
        if (ch == '\n') {
            uartLine[uartLineLength] = '\0';
            if (uartLineLength > 0) {
                JsonDocument doc;
                if (!deserializeJson(doc, uartLine)) {
                    const String type = doc["type"] | "";
                    const String newSsid = doc["ssid"] | "";
                    const String newPassword = doc["password"] | "";
                    if (type == "wifi_config" && !newSsid.isEmpty()) {
                        if (newSsid != wifiSsid || newPassword != wifiPassword) {
                            wifiSsid = newSsid;
                            wifiPassword = newPassword;
                            beginWiFiConnection();
                        } else if (WiFi.status() != WL_CONNECTED &&
                                   millis() - lastWifiRetryAt >= 10000) {
                            beginWiFiConnection();
                        }
                    } else if (type == "camera_command") {
                        const String command = doc["command"] | "";
                        if (command == "camera_start") {
                            setCameraRemoteEnabled(true);
                            sendCameraReport("camera_ack", "enabled");
                        } else if (command == "camera_stop") {
                            setCameraRemoteEnabled(false);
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
    Serial2.begin(115200, SERIAL_8N1, DENISKA_CAM_UART_RX_PIN, DENISKA_CAM_UART_TX_PIN);
    delay(500);
    Serial.println("\nDeniska ESP32-CAM UART Wi-Fi client");
    Serial.println("Waiting for Wi-Fi credentials from ESP32-S3 (CAM RX GPIO13 / TX GPIO14 by default).");

    camera_config_t config = {};
    config.ledc_channel = LEDC_CHANNEL_0;
    config.ledc_timer = LEDC_TIMER_0;
    config.pin_d0 = DENISKA_CAM_PIN_D0;
    config.pin_d1 = DENISKA_CAM_PIN_D1;
    config.pin_d2 = DENISKA_CAM_PIN_D2;
    config.pin_d3 = DENISKA_CAM_PIN_D3;
    config.pin_d4 = DENISKA_CAM_PIN_D4;
    config.pin_d5 = DENISKA_CAM_PIN_D5;
    config.pin_d6 = DENISKA_CAM_PIN_D6;
    config.pin_d7 = DENISKA_CAM_PIN_D7;
    config.pin_xclk = DENISKA_CAM_PIN_XCLK;
    config.pin_pclk = DENISKA_CAM_PIN_PCLK;
    config.pin_vsync = DENISKA_CAM_PIN_VSYNC;
    config.pin_href = DENISKA_CAM_PIN_HREF;
    config.pin_sccb_sda = DENISKA_CAM_PIN_SIOD;
    config.pin_sccb_scl = DENISKA_CAM_PIN_SIOC;
    config.pin_pwdn = DENISKA_CAM_PIN_PWDN;
    config.pin_reset = DENISKA_CAM_PIN_RESET;
    config.xclk_freq_hz = 20000000;
    config.pixel_format = PIXFORMAT_JPEG;
    config.frame_size = FRAMESIZE_VGA;
    config.jpeg_quality = 14;
    config.fb_count = 2;
    config.grab_mode = CAMERA_GRAB_LATEST;
    config.fb_location = psramFound() ? CAMERA_FB_IN_PSRAM : CAMERA_FB_IN_DRAM;

    startCameraWebServer(config);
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

    updateCameraPower();
    delay(10);
}
