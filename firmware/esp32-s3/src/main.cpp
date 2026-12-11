#include <Arduino.h>
#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <cstring>
#include <esp_system.h>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include <freertos/semphr.h>
#include <freertos/task.h>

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
volatile bool liveSessionActive = false;

// Account-free voice: the on-board BOOT button (GPIO0, active low) starts and
// stops a session. GPIO0 is only a strapping pin at reset, so it is free after boot.
constexpr uint8_t VOICE_BUTTON_PIN = 0;
constexpr unsigned long VOICE_BUTTON_DEBOUNCE_MS = 50;
// Safety stop slightly past the server's 120 s session cap.
constexpr unsigned long LOCAL_VOICE_MAX_MS = 130000;
bool localVoiceActive = false;
unsigned long localVoiceStartedAt = 0;
uint32_t localVoiceDisconnects = 0;
// Last backend heartbeat, for the setup page (written by the network task).
volatile int lastHeartbeatHttp = 0;
volatile unsigned long lastHeartbeatAtMs = 0;
String cameraStatus = "waiting_for_cam";
String cameraIp;
bool cameraWifiConnected = false;
bool cameraEnabled = false;
bool cameraServerConnected = false;
uint32_t cameraAckSequence = 0;

struct NetworkSnapshot {
    bool ready;
    char deviceId[40];
    char deviceToken[128];
    int rssi;
    char micStatus[16];
    char spkStatus[16];
    char streamStatus[16];
    char camStatus[24];
    bool camWifiConnected;
    bool camEnabled;
    bool camServerConnected;
};

struct QueuedCommand {
    char commandId[40];
    char name[32];
    char line1[84];
    char line2[84];
};

struct QueuedAck {
    char commandId[40];
    char body[512];
};

NetworkSnapshot netSnapshot = {};
SemaphoreHandle_t netMutex = nullptr;
QueueHandle_t incomingCmdQueue = nullptr;
QueueHandle_t outgoingAckQueue = nullptr;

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

void pollSessionState(const char* deviceToken) {
    if (!deviceToken || !deviceToken[0]) return;
    WiFiClientSecure network;
    network.setCACert(DENISKA_SERVER_ROOT_CA);
    HTTPClient http;
    if (!http.begin(network, sessionStateUrl())) return;
    http.setTimeout(3000);
    http.addHeader("X-Device-Token", deviceToken);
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

void postCommandAck(const char* deviceToken, const QueuedAck& ack) {
    if (!deviceToken || !deviceToken[0] || !ack.commandId[0]) return;
    WiFiClientSecure network;
    network.setCACert(DENISKA_SERVER_ROOT_CA);
    HTTPClient http;
    if (!http.begin(network, commandAckUrl(String(ack.commandId)))) return;
    http.setTimeout(4000);
    http.addHeader("Content-Type", "application/json");
    http.addHeader("X-Device-Token", deviceToken);
    const int code = http.POST(String(ack.body));
    Serial.printf("Remote command acknowledgement: HTTP %d\n", code);
    http.end();
}

void queueCommandAck(const char* commandId, bool success, JsonDocument& result) {
    if (!commandId || !commandId[0] || !outgoingAckQueue) return;
    QueuedAck queued = {};
    strlcpy(queued.commandId, commandId, sizeof(queued.commandId));
    JsonDocument ack;
    ack["status"] = success ? "completed" : "failed";
    ack["result"] = result.as<JsonVariant>();
    String body;
    serializeJson(ack, body);
    if (body.length() >= sizeof(queued.body)) {
        JsonDocument minimal;
        minimal["status"] = success ? "completed" : "failed";
        minimal["result"]["note"] = "Result truncated";
        body = "";
        serializeJson(minimal, body);
    }
    strlcpy(queued.body, body.c_str(), sizeof(queued.body));
    xQueueSend(outgoingAckQueue, &queued, pdMS_TO_TICKS(50));
}

void executeRemoteCommand(const QueuedCommand& command) {
    const char* name = command.name;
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
        DeniskaPeripherals::setStatus(command.line1, command.line2);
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
    queueCommandAck(command.commandId, success, result);
}

void pollRemoteCommands(const char* deviceToken) {
    if (!deviceToken || !deviceToken[0] || !incomingCmdQueue) return;
    WiFiClientSecure network;
    network.setCACert(DENISKA_SERVER_ROOT_CA);
    HTTPClient http;
    if (!http.begin(network, commandQueueUrl())) return;
    http.setTimeout(4000);
    http.addHeader("X-Device-Token", deviceToken);
    const int code = http.GET();
    if (code == 200) {
        JsonDocument response;
        if (!deserializeJson(response, http.getString())) {
            JsonArray commands = response["commands"].as<JsonArray>();
            for (JsonObject command : commands) {
                QueuedCommand item = {};
                strlcpy(item.commandId, command["command_id"] | "", sizeof(item.commandId));
                strlcpy(item.name, command["command"] | "", sizeof(item.name));
                JsonObject payload = command["payload"].as<JsonObject>();
                strlcpy(item.line1, payload["line1"] | "", sizeof(item.line1));
                strlcpy(item.line2, payload["line2"] | "", sizeof(item.line2));
                if (item.commandId[0]) {
                    xQueueSend(incomingCmdQueue, &item, 0);
                }
            }
        }
    } else if (code > 0) {
        Serial.printf("Remote command poll: HTTP %d\n", code);
    }
    http.end();
}

void sendHeartbeat(const NetworkSnapshot& snap) {
    if (!snap.ready || !snap.deviceId[0] || !snap.deviceToken[0]) return;
    WiFiClientSecure network;
    network.setCACert(DENISKA_SERVER_ROOT_CA);
    HTTPClient http;
    if (!http.begin(network, heartbeatUrl())) return;
    http.setTimeout(5000);
    http.addHeader("Content-Type", "application/json");
    http.addHeader("X-Device-Token", snap.deviceToken);
    JsonDocument payload;
    payload["device_id"] = snap.deviceId;
    payload["request_id"] = makeRequestId();
    payload["firmware_version"] = FIRMWARE_VERSION;
    payload["wifi_rssi"] = snap.rssi;
    payload["microphone_status"] = snap.micStatus;
    payload["speaker_status"] = snap.spkStatus;
    const char* reportedCameraStatus = "unknown";
    if (strcmp(snap.camStatus, "disabled") == 0) reportedCameraStatus = "disabled";
    else if (strcmp(snap.camStatus, "error") == 0) reportedCameraStatus = "error";
    else if (snap.camEnabled && snap.camWifiConnected)
        reportedCameraStatus = snap.camServerConnected ? "streaming" : "ready";
    else if (!snap.camWifiConnected && strcmp(snap.camStatus, "waiting_for_cam") != 0)
        reportedCameraStatus = "offline";
    payload["camera_status"] = reportedCameraStatus;
    payload["camera_enabled"] = snap.camEnabled;
    payload["camera_server_connected"] = snap.camServerConnected;
    payload["audio_stream_status"] = snap.streamStatus;
    String body;
    serializeJson(payload, body);
    const int statusCode = http.POST(body);
    Serial.printf("Owned-device heartbeat: HTTP %d\n", statusCode);
    lastHeartbeatHttp = statusCode;
    lastHeartbeatAtMs = millis();
    http.end();
}

void publishNetworkSnapshot() {
    if (!netMutex || xSemaphoreTake(netMutex, pdMS_TO_TICKS(5)) != pdTRUE) return;
    netSnapshot.ready = DeniskaProvisioning::ready();
    if (netSnapshot.ready) {
        strlcpy(netSnapshot.deviceId, DeniskaProvisioning::deviceId().c_str(), sizeof(netSnapshot.deviceId));
        strlcpy(netSnapshot.deviceToken, DeniskaProvisioning::deviceToken().c_str(), sizeof(netSnapshot.deviceToken));
        netSnapshot.rssi = WiFi.RSSI();
        strlcpy(netSnapshot.micStatus, DeniskaAudio::microphoneStatus(), sizeof(netSnapshot.micStatus));
        strlcpy(netSnapshot.spkStatus, DeniskaAudio::speakerStatus(), sizeof(netSnapshot.spkStatus));
        strlcpy(netSnapshot.streamStatus, DeniskaAudio::streamStatus(), sizeof(netSnapshot.streamStatus));
        strlcpy(netSnapshot.camStatus, cameraStatus.c_str(), sizeof(netSnapshot.camStatus));
        netSnapshot.camWifiConnected = cameraWifiConnected;
        netSnapshot.camEnabled = cameraEnabled;
        netSnapshot.camServerConnected = cameraServerConnected;
    } else {
        netSnapshot.deviceId[0] = '\0';
        netSnapshot.deviceToken[0] = '\0';
    }
    xSemaphoreGive(netMutex);
}

void networkWorkerTask(void*) {
    unsigned long lastSessionPollAt = 0;
    unsigned long lastCommandPollAt = 0;
    unsigned long lastHeartbeatAt = 0;
    while (true) {
        NetworkSnapshot snap = {};
        if (netMutex && xSemaphoreTake(netMutex, pdMS_TO_TICKS(20)) == pdTRUE) {
            snap = netSnapshot;
            xSemaphoreGive(netMutex);
        }
        if (!snap.ready) {
            vTaskDelay(pdMS_TO_TICKS(250));
            continue;
        }
        QueuedAck ack = {};
        while (outgoingAckQueue && xQueueReceive(outgoingAckQueue, &ack, 0) == pdTRUE) {
            postCommandAck(snap.deviceToken, ack);
        }
        const unsigned long now = millis();
        if (lastSessionPollAt == 0 || now - lastSessionPollAt >= SESSION_POLL_INTERVAL_MS) {
            lastSessionPollAt = now;
            pollSessionState(snap.deviceToken);
        }
        if (lastCommandPollAt == 0 || now - lastCommandPollAt >= COMMAND_POLL_INTERVAL_MS) {
            lastCommandPollAt = now;
            pollRemoteCommands(snap.deviceToken);
        }
        if (lastHeartbeatAt == 0 || now - lastHeartbeatAt >= HEARTBEAT_INTERVAL_MS) {
            lastHeartbeatAt = now;
            sendHeartbeat(snap);
        }
        vTaskDelay(pdMS_TO_TICKS(100));
    }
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
// Token voice should use: the paired device token, else the optional shared key.
String voiceToken() {
    if (DeniskaProvisioning::ready()) return DeniskaProvisioning::deviceToken();
#ifdef DENISKA_SHARED_DEVICE_TOKEN
    if (DeniskaProvisioning::online()) return String(DENISKA_SHARED_DEVICE_TOKEN);
#endif
    return String();
}

const char* resetReasonText() {
    switch (esp_reset_reason()) {
        case ESP_RST_POWERON: return "power on / RST button";
        case ESP_RST_SW: return "software restart";
        case ESP_RST_PANIC: return "crash (panic)";
        case ESP_RST_INT_WDT:
        case ESP_RST_TASK_WDT:
        case ESP_RST_WDT: return "watchdog";
        case ESP_RST_BROWNOUT: return "brownout (weak power)";
        case ESP_RST_DEEPSLEEP: return "deep sleep wake";
        default: return "other";
    }
}

// Board details shown on the http://192.168.4.1 status page.
void fillBoardStatus(JsonObject status) {
    status["firmware"] = FIRMWARE_VERSION;
    status["chip"] = ESP.getChipModel();
    status["uptime_s"] = millis() / 1000;
    status["free_heap"] = ESP.getFreeHeap();
    status["free_psram"] = ESP.getFreePsram();
    status["reset_reason"] = resetReasonText();

    JsonObject voice = status["voice"].to<JsonObject>();
    const bool paired = DeniskaProvisioning::ready();
    voice["mode"] = paired ? "paired" : (voiceToken().length() ? "shared_key" : "unavailable");
    voice["button_session"] = localVoiceActive;
    voice["web_session"] = static_cast<bool>(liveSessionActive);
    voice["stream"] = DeniskaAudio::streamStatus();
    voice["microphone"] = DeniskaAudio::microphoneStatus();
    voice["speaker"] = DeniskaAudio::speakerStatus();

    JsonObject camera = status["camera"].to<JsonObject>();
    camera["status"] = cameraStatus;
    camera["ip"] = cameraIp;
    camera["wifi"] = cameraWifiConnected;
    camera["enabled"] = cameraEnabled;
    camera["server_connected"] = cameraServerConnected;

    JsonObject heartbeat = status["heartbeat"].to<JsonObject>();
    heartbeat["last_http"] = static_cast<int>(lastHeartbeatHttp);
    if (lastHeartbeatAtMs) heartbeat["seconds_ago"] = (millis() - lastHeartbeatAtMs) / 1000;
}

// Starts or stops an on-device voice session (BOOT button or status-page button).
// Returns whether a session is active afterwards.
bool setLocalVoice(bool start, const char* source) {
    if (!start) {
        if (localVoiceActive) Serial.printf("Voice (%s): session stopped.\n", source);
        localVoiceActive = false;
        return false;
    }
    if (localVoiceActive) return true;
    if (voiceToken().length() == 0) {
        Serial.printf("Voice (%s): not online, or not paired and no shared key in secrets.h.\n", source);
        return false;
    }
    localVoiceActive = true;
    localVoiceStartedAt = millis();
    localVoiceDisconnects = DeniskaAudio::disconnectCount();
    Serial.printf("Voice (%s): session started.\n", source);
    return true;
}

bool setVoiceFromPage(bool start) { return setLocalVoice(start, "status page"); }

void updateVoiceButton(bool canTalk) {
    static bool lastLevel = HIGH;
    static unsigned long lastChangeAt = 0;
    const bool level = digitalRead(VOICE_BUTTON_PIN);
    const unsigned long now = millis();
    if (level != lastLevel && now - lastChangeAt >= VOICE_BUTTON_DEBOUNCE_MS) {
        lastChangeAt = now;
        lastLevel = level;
        if (level == LOW) setLocalVoice(!localVoiceActive, "BOOT button");  // pressed
    }
    // A local session ends when the server closes it (time/turn/daily limit or a
    // failed connect) so the audio code never loops reconnecting on its own.
    if (localVoiceActive &&
        (DeniskaAudio::disconnectCount() != localVoiceDisconnects ||
         now - localVoiceStartedAt >= LOCAL_VOICE_MAX_MS || !canTalk)) {
        localVoiceActive = false;
        Serial.println("Voice: session ended.");
    }
}
} // namespace

void setup() {
    Serial.begin(115200);
    delay(300);
    Serial.printf("\nDeniska AI Learning Companion - ESP32-S3 client %s\n", FIRMWARE_VERSION);
    Serial.println("INMP441/MAX98357A I2S audio path initializing.");
    DeniskaPeripherals::begin();
    pinMode(VOICE_BUTTON_PIN, INPUT_PULLUP);
    DeniskaAudio::begin(DENISKA_API_BASE_URL);
    Serial1.begin(115200, SERIAL_8N1, DENISKA_CAM_UART_RX_PIN, DENISKA_CAM_UART_TX_PIN);
    Serial.printf("Camera UART bridge ready (S3 TX GPIO%d / RX GPIO%d to CAM U0R/U0T).\n",
                  DENISKA_CAM_UART_TX_PIN, DENISKA_CAM_UART_RX_PIN);
    DeniskaProvisioning::setStatusExtras(fillBoardStatus);
    DeniskaProvisioning::setVoiceControl(setVoiceFromPage);
    DeniskaProvisioning::begin(DENISKA_API_BASE_URL);
    netMutex = xSemaphoreCreateMutex();
    incomingCmdQueue = xQueueCreate(8, sizeof(QueuedCommand));
    outgoingAckQueue = xQueueCreate(8, sizeof(QueuedAck));
    xTaskCreatePinnedToCore(networkWorkerTask, "deniska_net", 10240, nullptr, 1, nullptr, 0);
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
    QueuedCommand cmd = {};
    while (incomingCmdQueue && xQueueReceive(incomingCmdQueue, &cmd, 0) == pdTRUE) {
        executeRemoteCommand(cmd);
    }
    const unsigned long now = millis();
    if (lastCameraCredentialPushAt == 0 || now - lastCameraCredentialPushAt >= CAMERA_CREDENTIAL_PUSH_MS) {
        lastCameraCredentialPushAt = now;
        syncCameraCredentials();
    }
    const String token = voiceToken();
    const bool canTalk = token.length() > 0;
    updateVoiceButton(canTalk);
    DeniskaAudio::update(canTalk, token, liveSessionActive || localVoiceActive);
    publishNetworkSnapshot();
    delay(10);
}
