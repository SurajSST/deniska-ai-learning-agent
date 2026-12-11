#include <Arduino.h>
#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <esp_system.h>

#include "secrets.h"
#include "peripherals.h"
#include "provisioning.h"
#include "audio_stream.h"
#include "hardware_config.h"
#include "server_root_ca.h"

#ifndef DENISKA_CAM_UART_TX_PIN
#define DENISKA_CAM_UART_TX_PIN 1
#endif
#ifndef DENISKA_CAM_UART_RX_PIN
#define DENISKA_CAM_UART_RX_PIN 2
#endif

#ifndef DENISKA_API_BASE_URL
#error "Define DENISKA_API_BASE_URL in include/secrets.h"
#endif

namespace {
constexpr char FIRMWARE_VERSION[] = "0.4.2";
constexpr unsigned long HEARTBEAT_INTERVAL_MS = 30000;
constexpr unsigned long SESSION_POLL_INTERVAL_MS = 5000;
constexpr unsigned long CAMERA_CREDENTIAL_PUSH_MS = 10000;
constexpr unsigned long COMMAND_POLL_INTERVAL_MS = 3000;
unsigned long lastCameraCredentialPushAt = 0;
unsigned long lastCommandPollAt = 0;
unsigned long lastHeartbeatAt = 0;
unsigned long lastSessionPollAt = 0;
bool liveSessionActive = false;
String cameraStatus = "waiting_for_cam";
String cameraIp;
bool cameraWifiConnected = false;
bool cameraEnabled = false;
bool cameraServerConnected = false;
uint32_t cameraAckSequence = 0;

String sessionStateUrl() {
    String base = DENISKA_API_BASE_URL;
    while (base.endsWith("/")) base.remove(base.length() - 1);
    return base + "/api/v1/device/owned/session-state";
}

String heartbeatUrl() {
    String base = DENISKA_API_BASE_URL;
    while (base.endsWith("/")) base.remove(base.length() - 1);
    return base + "/api/v1/device/owned/heartbeat";
}

String commandQueueUrl() {
    String base = DENISKA_API_BASE_URL;
    while (base.endsWith("/")) base.remove(base.length() - 1);
    return base + "/api/v1/device/owned/commands";
}

String commandAckUrl(const String& commandId) {
    return commandQueueUrl() + "/" + commandId + "/ack";
}

String makeRequestId() {
    char value[37];
    const uint32_t a = esp_random(), b = esp_random(), c = esp_random(), d = esp_random();
    snprintf(value, sizeof(value), "%08lx-%04lx-4%03lx-%04lx-%08lx%04lx",
        static_cast<unsigned long>(a), static_cast<unsigned long>((b >> 16) & 0xffff),
        static_cast<unsigned long>(c & 0x0fff),
        static_cast<unsigned long>((d >> 16) & 0x3fff) | 0x8000,
        static_cast<unsigned long>(d), static_cast<unsigned long>(esp_random() & 0xffff));
    return String(value);
}

void handleCameraUartMessages() {
    static char buffer[768];
    static size_t length = 0;
    while (Serial1.available() > 0) {
        const char ch = static_cast<char>(Serial1.read());
        if (ch == '\r') continue;
        if (ch == '\n') {
            buffer[length] = '\0';
            if (length) {
                JsonDocument message;
                if (!deserializeJson(message, buffer)) {
                    const char* type = message["type"] | "";
                    if (strcmp(type, "camera_status") == 0 || strcmp(type, "camera_ack") == 0) {
                        cameraStatus = message["status"] | cameraStatus;
                        cameraIp = message["ip"] | cameraIp;
                        cameraWifiConnected = message["wifi_connected"] | cameraWifiConnected;
                        cameraEnabled = message["camera_enabled"] | cameraEnabled;
                        cameraServerConnected = message["server_connected"] | cameraServerConnected;
                        if (strcmp(type, "camera_ack") == 0) ++cameraAckSequence;
                        Serial.printf("Camera report: %s, Wi-Fi %s, server %s, IP %s\n",
                            cameraStatus.c_str(), cameraWifiConnected ? "connected" : "disconnected",
                            cameraServerConnected ? "receiving frames" : "waiting for frames", cameraIp.c_str());
                    }
                }
            }
            length = 0;
        } else if (length < sizeof(buffer) - 1) {
            buffer[length++] = ch;
        } else {
            length = 0;
            Serial.println("Camera UART response too long; discarded.");
        }
    }
}

void syncCameraCredentials() {
    const String& networkName = DeniskaProvisioning::wifiSsid();
    JsonDocument credentials;
    if (networkName.isEmpty()) {
        // Keep the UART link observable even before first Wi-Fi provisioning.
        // This probe carries no credentials and lets the camera report whether
        // the physical TX/RX path is working.
        credentials["type"] = "camera_command";
        credentials["command"] = "camera_status";
        String probe;
        serializeJson(credentials, probe);
        Serial1.println(probe);
        Serial.println("No saved Wi-Fi settings yet; requested camera status over UART.");
        return;
    }
    credentials["type"] = "wifi_config";
    credentials["ssid"] = networkName;
    credentials["password"] = DeniskaProvisioning::wifiPassword();
    credentials["api_base_url"] = DENISKA_API_BASE_URL;
    credentials["device_id"] = DeniskaProvisioning::deviceId();
    credentials["device_token"] = DeniskaProvisioning::deviceToken();
    credentials["camera_id"] = "deniska-cam";
    String line;
    serializeJson(credentials, line);
    Serial1.println(line);
}

void pollSessionState() {
    if (!DeniskaProvisioning::ready()) return;
    WiFiClientSecure network;
    network.setCACert(DENISKA_SERVER_ROOT_CA);
    HTTPClient http;
    if (!http.begin(network, sessionStateUrl())) return;
    http.setTimeout(3000);
    http.addHeader("X-Device-Token", DeniskaProvisioning::deviceToken());
    const int statusCode = http.GET();
    if (statusCode == 200) {
        JsonDocument response;
        if (!deserializeJson(response, http.getString())) {
            liveSessionActive = response["session_active"] | false;
        }
    } else if (statusCode > 0) {
        Serial.printf("Session-state poll: HTTP %d\n", statusCode);
    }
    http.end();
}

void acknowledgeCommand(const String& commandId, bool success, JsonDocument& result) {
    if (commandId.isEmpty()) return;
    WiFiClientSecure network;
    network.setCACert(DENISKA_SERVER_ROOT_CA);
    HTTPClient http;
    if (!http.begin(network, commandAckUrl(commandId))) return;
    http.setTimeout(4000);
    http.addHeader("Content-Type", "application/json");
    http.addHeader("X-Device-Token", DeniskaProvisioning::deviceToken());
    JsonDocument ack;
    ack["status"] = success ? "completed" : "failed";
    ack["result"] = result.as<JsonVariant>();
    String body;
    serializeJson(ack, body);
    const int code = http.POST(body);
    Serial.printf("Remote command acknowledgement: HTTP %d\n", code);
    http.end();
}

void executeRemoteCommand(JsonObject command) {
    const String commandId = command["command_id"] | "";
    const char* name = command["command"] | "";
    JsonDocument result;
    bool success = true;

    if (strcmp(name, "get_status") == 0) {
        result["firmware_version"] = FIRMWARE_VERSION;
        result["wifi_rssi"] = WiFi.RSSI();
        result["microphone"] = DeniskaAudio::microphoneStatus();
        result["speaker"] = DeniskaAudio::speakerStatus();
        result["audio_stream"] = DeniskaAudio::streamStatus();
        result["camera"] = cameraStatus;
        result["camera_wifi_connected"] = cameraWifiConnected;
        result["camera_server_connected"] = cameraServerConnected;
    } else if (strcmp(name, "start_voice") == 0 || strcmp(name, "stop_voice") == 0) {
        result["session_active"] = strcmp(name, "start_voice") == 0;
        result["note"] = "Voice session state is controlled by the authenticated server.";
    } else if (strcmp(name, "lcd_message") == 0) {
        JsonObject payload = command["payload"].as<JsonObject>();
        const String line1 = payload["line1"] | "";
        const String line2 = payload["line2"] | "";
        DeniskaPeripherals::setStatus(line1.c_str(), line2.c_str());
        result["display_request_accepted"] = true;
    } else if (strcmp(name, "camera_start") == 0 ||
               strcmp(name, "camera_stop") == 0 ||
               strcmp(name, "camera_status") == 0) {
        JsonDocument request;
        request["type"] = "camera_command";
        request["command"] = name;
        String line;
        serializeJson(request, line);
        const uint32_t previousAck = cameraAckSequence;
        Serial1.println(line);
        if (strcmp(name, "camera_start") == 0 || strcmp(name, "camera_stop") == 0) {
            const String expected = strcmp(name, "camera_start") == 0 ? "enabled" : "disabled";
            const unsigned long waitStarted = millis();
            while (cameraAckSequence == previousAck && millis() - waitStarted < 1800) {
                handleCameraUartMessages();
                delay(10);
            }
            success = cameraAckSequence != previousAck && cameraStatus == expected;
            if (!success) result["error"] = "ESP32-CAM did not acknowledge the requested state.";
        }
        result["camera_command_sent"] = name;
        result["camera_status"] = cameraStatus;
        result["camera_wifi_connected"] = cameraWifiConnected;
        result["camera_server_connected"] = cameraServerConnected;
        result["camera_ip"] = cameraIp;
    } else {
        success = false;
        result["error"] = "Unsupported command.";
    }

    Serial.printf("Remote command %s: %s\n", name, success ? "accepted" : "rejected");
    acknowledgeCommand(commandId, success, result);
}

void pollRemoteCommands() {
    if (!DeniskaProvisioning::ready() || WiFi.status() != WL_CONNECTED) return;
    WiFiClientSecure network;
    network.setCACert(DENISKA_SERVER_ROOT_CA);
    HTTPClient http;
    if (!http.begin(network, commandQueueUrl())) return;
    http.setTimeout(4000);
    http.addHeader("X-Device-Token", DeniskaProvisioning::deviceToken());
    const int code = http.GET();
    if (code == 200) {
        JsonDocument response;
        if (!deserializeJson(response, http.getString())) {
            JsonArray commands = response["commands"].as<JsonArray>();
            for (JsonObject command : commands) executeRemoteCommand(command);
        }
    } else if (code > 0) {
        Serial.printf("Remote command poll: HTTP %d\n", code);
    }
    http.end();
}

void sendHeartbeat() {
    if (!DeniskaProvisioning::ready()) return;
    WiFiClientSecure network;
    network.setCACert(DENISKA_SERVER_ROOT_CA);
    HTTPClient http;
    if (!http.begin(network, heartbeatUrl())) return;
    http.setTimeout(5000);
    http.addHeader("Content-Type", "application/json");
    http.addHeader("X-Device-Token", DeniskaProvisioning::deviceToken());
    JsonDocument payload;
    payload["device_id"] = DeniskaProvisioning::deviceId();
    payload["request_id"] = makeRequestId();
    payload["firmware_version"] = FIRMWARE_VERSION;
    payload["wifi_rssi"] = WiFi.RSSI();
    payload["microphone_status"] = DeniskaAudio::microphoneStatus();
    payload["speaker_status"] = DeniskaAudio::speakerStatus();
    const char* reportedCameraStatus = "unknown";
    if (cameraStatus == "disabled") reportedCameraStatus = "disabled";
    else if (cameraStatus == "error") reportedCameraStatus = "error";
    else if (cameraEnabled && cameraWifiConnected)
        reportedCameraStatus = cameraServerConnected ? "streaming" : "ready";
    else if (!cameraWifiConnected && cameraStatus != "waiting_for_cam")
        reportedCameraStatus = "offline";
    payload["camera_status"] = reportedCameraStatus;
    payload["camera_enabled"] = cameraEnabled;
    payload["camera_server_connected"] = cameraServerConnected;
    payload["audio_stream_status"] = DeniskaAudio::streamStatus();
    String body;
    serializeJson(payload, body);
    const int statusCode = http.POST(body);
    Serial.printf("Owned-device heartbeat: HTTP %d\n", statusCode);
    http.end();
}

void processSerialCommand(const char* command) {
    if (command[0] == 'd' || command[0] == 'D') {
        if (command[1] != '\0') {
            Serial.println("Usage: d");
        } else if (!DeniskaPeripherals::startRewardDispense()) {
            Serial.println("Dispense not started (servo disabled or cycle busy).");
        }
        return;
    }

    if (command[0] == 'a' || command[0] == 'A') {
        if (command[1] == '\0') {
            Serial.println("Usage: a<angle>, for example a90.");
            return;
        }
        int angle = 0;
        for (size_t i = 1; command[i] != '\0'; ++i) {
            if (command[i] < '0' || command[i] > '9') {
                Serial.println("Invalid angle. Use a whole number from 0 to 180.");
                return;
            }
            angle = angle * 10 + (command[i] - '0');
            if (angle > 180) {
                Serial.println("Angle rejected: maximum accepted input is 180 degrees.");
                return;
            }
        }
        if (DeniskaPeripherals::setServoAngle(angle)) {
            Serial.printf("Servo angle command accepted: %d degrees.\n", angle);
        } else {
            Serial.println("Angle command rejected (servo disabled, busy, or outside configured safe limits).");
        }
        return;
    }

    if (command[0] == '?' || command[0] == 'h' || command[0] == 'H') {
        Serial.println("Commands: a<angle> = supervised servo angle test within configured limits;");
        Serial.println("          d = run one configured dispense cycle; ? = help.");
        return;
    }

    Serial.println("Unknown command. Send ? for help.");
}

void handleSerialCommands() {
    static char commandBuffer[16];
    static size_t commandLength = 0;

    while (Serial.available() > 0) {
        const char incoming = static_cast<char>(Serial.read());
        if (incoming == '\r' || incoming == '\n') {
            if (commandLength > 0) {
                commandBuffer[commandLength] = '\0';
                processSerialCommand(commandBuffer);
                commandLength = 0;
            }
        } else if (incoming >= 32 && incoming <= 126) {
            if (commandLength < sizeof(commandBuffer) - 1) {
                commandBuffer[commandLength++] = incoming;
            } else {
                commandLength = 0;
                Serial.println("Command too long; discarded.");
            }
        }
    }
}
} // namespace

void setup() {
    Serial.begin(115200);
    delay(300);
    Serial.printf("\nDeniska AI Learning Companion - ESP32-S3 client %s\n", FIRMWARE_VERSION);
    Serial.println("INMP441/MAX98357A I2S audio path initializing.");
    DeniskaPeripherals::begin();
    DeniskaAudio::begin(DENISKA_API_BASE_URL);
    Serial1.begin(115200, SERIAL_8N1, DENISKA_CAM_UART_RX_PIN, DENISKA_CAM_UART_TX_PIN);
    Serial.println("Camera UART bridge ready (S3 TX GPIO1 / RX GPIO2 to CAM U0R/U0T).");
    DeniskaProvisioning::begin(DENISKA_API_BASE_URL);
    // Push saved camera Wi-Fi/server setup before the local greeting playback.
    // The greeting data and speaker configuration are unchanged; this prevents
    // its blocking playback from delaying camera network setup after boot.
    syncCameraCredentials();
    DeniskaAudio::playStartupGreeting();
}

void loop() {
    DeniskaProvisioning::update();
    DeniskaPeripherals::update();
    handleSerialCommands();
    handleCameraUartMessages();
    const unsigned long now = millis();
    if (DeniskaProvisioning::ready() &&
        (lastSessionPollAt == 0 || now - lastSessionPollAt >= SESSION_POLL_INTERVAL_MS)) {
        lastSessionPollAt = now;
        pollSessionState();
    }
    if (lastCameraCredentialPushAt == 0 || now - lastCameraCredentialPushAt >= CAMERA_CREDENTIAL_PUSH_MS) {
        lastCameraCredentialPushAt = now;
        syncCameraCredentials();
    }
    DeniskaAudio::update(DeniskaProvisioning::ready(), DeniskaProvisioning::deviceToken(), liveSessionActive);
    if (DeniskaProvisioning::ready() &&
        (lastCommandPollAt == 0 || now - lastCommandPollAt >= COMMAND_POLL_INTERVAL_MS)) {
        lastCommandPollAt = now;
        pollRemoteCommands();
    }
    if (DeniskaProvisioning::ready() &&
        (lastHeartbeatAt == 0 || now - lastHeartbeatAt >= HEARTBEAT_INTERVAL_MS)) {
        lastHeartbeatAt = now;
        sendHeartbeat();
    }
    delay(10);
}
