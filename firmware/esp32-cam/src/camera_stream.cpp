#include "camera_stream.h"

#include <Arduino.h>
#include <esp_camera.h>
#include <esp_http_server.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <cstring>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include "../../esp32-s3/include/server_root_ca.h"

static httpd_handle_t camera_httpd = nullptr;
static camera_config_t savedCameraConfig = {};
static bool cameraInitialized = false;
static volatile bool streamActive = false;
static volatile bool remoteEnabled = false;
static unsigned long lastCameraUseAt = 0;
static constexpr unsigned long CAMERA_IDLE_TIMEOUT_MS = 15000;

static const char *STREAM_TYPE = "multipart/x-mixed-replace;boundary=deniska_frame";
static const char *STREAM_BOUNDARY = "\r\n--deniska_frame\r\n";
static const char *STREAM_PART = "Content-Type: image/jpeg\r\nContent-Length: %u\r\n\r\n";

static bool ensureCameraReady() {
    if (cameraInitialized) return true;
    WiFi.setSleep(false);
    const esp_err_t result = esp_camera_init(&savedCameraConfig);
    if (result != ESP_OK) {
        Serial.printf("On-demand camera initialization failed: 0x%04X\n", result);
        return false;
    }
    cameraInitialized = true;
    lastCameraUseAt = millis();
    Serial.println("Camera sensor powered up for a live request.");
    return true;
}

static esp_err_t statusHandler(httpd_req_t *req) {
    if (!remoteEnabled) return httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "Camera remotely disabled");
    httpd_resp_set_type(req, "application/json");
    httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
    return httpd_resp_sendstr(req,
        "{\"status\":\"ready\",\"camera\":\"on-demand\",\"stream\":\"/stream\",\"capture\":\"/capture\"}");
}

static esp_err_t captureHandler(httpd_req_t *req) {
    if (!remoteEnabled) return httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "Camera remotely disabled");
    if (!ensureCameraReady()) {
        return httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "Camera initialization failed");
    }
    camera_fb_t *frame = esp_camera_fb_get();
    if (!frame) return httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "Camera capture failed");
    httpd_resp_set_type(req, "image/jpeg");
    httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store, no-cache, must-revalidate");
    const esp_err_t result = httpd_resp_send(req,
        reinterpret_cast<const char *>(frame->buf), frame->len);
    esp_camera_fb_return(frame);
    lastCameraUseAt = millis();
    return result;
}

static esp_err_t streamHandler(httpd_req_t *req) {
    if (!remoteEnabled) return httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "Camera remotely disabled");
    if (!ensureCameraReady()) {
        return httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "Camera initialization failed");
    }
    streamActive = true;
    httpd_resp_set_type(req, STREAM_TYPE);
    httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store, no-cache, must-revalidate");

    while (remoteEnabled) {
        camera_fb_t *frame = esp_camera_fb_get();
        if (!frame) break;
        char part[80];
        const int partLen = snprintf(part, sizeof(part), STREAM_PART,
                                     static_cast<unsigned>(frame->len));
        esp_err_t result = httpd_resp_send_chunk(req, STREAM_BOUNDARY, strlen(STREAM_BOUNDARY));
        if (result == ESP_OK) result = httpd_resp_send_chunk(req, part, partLen);
        if (result == ESP_OK) {
            result = httpd_resp_send_chunk(req,
                reinterpret_cast<const char *>(frame->buf), frame->len);
        }
        esp_camera_fb_return(frame);
        lastCameraUseAt = millis();
        if (result != ESP_OK) break;
        vTaskDelay(pdMS_TO_TICKS(50));
    }

    streamActive = false;
    lastCameraUseAt = millis();
    httpd_resp_send_chunk(req, nullptr, 0);
    return ESP_OK;
}

bool startCameraWebServer(const camera_config_t& config) {
    savedCameraConfig = config;
    httpd_config_t serverConfig = HTTPD_DEFAULT_CONFIG();
    serverConfig.server_port = 80;
    serverConfig.ctrl_port = 32768;
    serverConfig.max_uri_handlers = 4;

    httpd_uri_t statusUri = {
        .uri = "/status", .method = HTTP_GET, .handler = statusHandler, .user_ctx = nullptr
    };
    httpd_uri_t captureUri = {
        .uri = "/capture", .method = HTTP_GET, .handler = captureHandler, .user_ctx = nullptr
    };
    httpd_uri_t streamUri = {
        .uri = "/stream", .method = HTTP_GET, .handler = streamHandler, .user_ctx = nullptr
    };

    if (httpd_start(&camera_httpd, &serverConfig) == ESP_OK) {
        httpd_register_uri_handler(camera_httpd, &statusUri);
        httpd_register_uri_handler(camera_httpd, &captureUri);
        httpd_register_uri_handler(camera_httpd, &streamUri);
        Serial.println("Camera HTTP server ready; sensor remains powered down until /stream or /capture.");
        return true;
    } else {
        Serial.println("Camera web server failed to start.");
        return false;
    }
}

void updateCameraPower() {
    if (cameraInitialized && !streamActive &&
        millis() - lastCameraUseAt >= CAMERA_IDLE_TIMEOUT_MS) {
        const esp_err_t result = esp_camera_deinit();
        if (result == ESP_OK) {
            cameraInitialized = false;
            WiFi.setSleep(true);
            Serial.println("Camera sensor powered down after idle timeout.");
        } else {
            Serial.printf("Camera power-down failed: 0x%04X\n", result);
            lastCameraUseAt = millis();
        }
    }
}

void setCameraRemoteEnabled(bool enabled) {
    remoteEnabled = enabled;
    if (!enabled) lastCameraUseAt = millis();
}

bool cameraRemoteEnabled() {
    return remoteEnabled;
}

bool uploadCameraFrame(const char* apiBaseUrl, const char* deviceId,
                       const char* deviceToken, const char* cameraId) {
    if (!remoteEnabled || WiFi.status() != WL_CONNECTED || !apiBaseUrl ||
        !deviceId || !deviceToken || !cameraId || !deviceId[0] ||
        !deviceToken[0] || !apiBaseUrl[0]) {
        return false;
    }
    if (!ensureCameraReady()) return false;

    camera_fb_t* frame = esp_camera_fb_get();
    if (!frame) {
        Serial.println("Camera frame capture failed.");
        return false;
    }
    if (frame->format != PIXFORMAT_JPEG || frame->len < 3 || frame->len > 512 * 1024) {
        esp_camera_fb_return(frame);
        Serial.println("Camera frame rejected by JPEG/size limit.");
        return false;
    }

    String base = apiBaseUrl;
    while (base.endsWith("/")) base.remove(base.length() - 1);
    const String url = base + "/api/v1/device/camera/live-frame";
    WiFiClientSecure client;
    client.setCACert(DENISKA_SERVER_ROOT_CA);
    HTTPClient http;
    http.setTimeout(6000);
    if (!http.begin(client, url)) {
        esp_camera_fb_return(frame);
        return false;
    }
    http.addHeader("Content-Type", "image/jpeg");
    http.addHeader("X-Device-ID", deviceId);
    http.addHeader("X-Device-Token", deviceToken);
    http.addHeader("X-Camera-ID", cameraId);
    const int code = http.POST(frame->buf, frame->len);
    http.end();
    esp_camera_fb_return(frame);
    lastCameraUseAt = millis();
    if (code != 200) {
        Serial.printf("Live camera upload failed: HTTP %d\n", code);
        return false;
    }
    return true;
}
