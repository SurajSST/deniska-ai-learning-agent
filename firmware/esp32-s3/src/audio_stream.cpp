#include "audio_stream.h"

#include <Arduino.h>
#include <ArduinoJson.h>
#include <WiFi.h>
#include <WebSocketsClient.h>
#include <cstring>
#include <cstdlib>
#include <driver/i2s.h>
#include <freertos/FreeRTOS.h>
#include <freertos/semphr.h>
#include <freertos/task.h>

#include "hardware_config.h"
#include "server_root_ca.h"
#if __has_include("startup_greeting_data.h")
#include "startup_greeting_data.h"
#define DENISKA_HAS_STARTUP_GREETING 1
#else
#define DENISKA_HAS_STARTUP_GREETING 0
#endif

namespace DeniskaAudio {
namespace {
constexpr i2s_port_t MIC_PORT = I2S_NUM_0;
constexpr i2s_port_t SPEAKER_PORT = I2S_NUM_1;
constexpr size_t SAMPLES_PER_CHUNK = 256;
constexpr size_t PSRAM_RING_CAPACITY = 524288;
constexpr size_t DRAM_RING_CAPACITY = 65536;
WebSocketsClient socket;
String apiBase;
String currentToken;
bool micReady = false;
bool speakerReady = false;
bool socketConnected = false;
uint32_t socketDisconnects = 0;
bool socketStarted = false;
bool activeRequested = false;
bool micDriverInstalled = false;
bool speakerDriverInstalled = false;
volatile bool assistantSpeaking = false;
unsigned long micIgnoreUntil = 0;
unsigned long lastConnectAttempt = 0;
unsigned long lastI2sRetryAt = 0;
uint8_t* ringBuffer = nullptr;
size_t ringCapacity = 0;
size_t ringHead = 0;
size_t ringTail = 0;
size_t ringCount = 0;
SemaphoreHandle_t ringMutex = nullptr;
TaskHandle_t speakerTaskHandle = nullptr;
volatile bool speakerTaskRunning = false;
volatile bool speakerFlushRequested = false;

// Moderate speaker-only gain. Microphone input is not affected.
constexpr float SPEAKER_GAIN = 1.25f;

void applySpeakerGain(int16_t* samples, size_t count) {
    for (size_t i = 0; i < count; ++i) {
        int32_t value = static_cast<int32_t>(samples[i] * SPEAKER_GAIN);
        if (value > 32767) value = 32767;
        if (value < -32768) value = -32768;
        samples[i] = static_cast<int16_t>(value);
    }
}

void clearSpeakerQueue() {
    if (speakerDriverInstalled) i2s_zero_dma_buffer(SPEAKER_PORT);
}

bool ensureRingBuffer() {
    if (ringMutex == nullptr) {
        ringMutex = xSemaphoreCreateMutex();
        if (ringMutex == nullptr) return false;
    }
    if (ringBuffer != nullptr) return true;
    if (psramFound()) {
        ringBuffer = static_cast<uint8_t*>(ps_malloc(PSRAM_RING_CAPACITY));
        if (ringBuffer != nullptr) {
            ringCapacity = PSRAM_RING_CAPACITY;
            return true;
        }
    }
    ringBuffer = static_cast<uint8_t*>(malloc(DRAM_RING_CAPACITY));
    if (ringBuffer != nullptr) {
        ringCapacity = DRAM_RING_CAPACITY;
        return true;
    }
    return false;
}

void clearRingBuffer() {
    speakerFlushRequested = true;
    if (ringMutex && xSemaphoreTake(ringMutex, pdMS_TO_TICKS(50)) == pdTRUE) {
        ringHead = 0;
        ringTail = 0;
        ringCount = 0;
        xSemaphoreGive(ringMutex);
    }
}

size_t ringBufferedBytes() {
    if (!ringMutex) return 0;
    size_t count = 0;
    if (xSemaphoreTake(ringMutex, pdMS_TO_TICKS(10)) == pdTRUE) {
        count = ringCount;
        xSemaphoreGive(ringMutex);
    }
    return count;
}

void enqueueSpeakerAudio(const uint8_t* data, size_t length) {
    if (!data || length < 2 || !ringBuffer || !ringMutex) return;
    const size_t alignedLen = length & ~static_cast<size_t>(1);
    if (xSemaphoreTake(ringMutex, pdMS_TO_TICKS(20)) == pdTRUE) {
        const size_t freeBytes = ringCapacity - ringCount;
        const size_t toWrite = alignedLen <= freeBytes ? alignedLen : (freeBytes & ~static_cast<size_t>(1));
        if (toWrite > 0) {
            const size_t firstPart = (toWrite <= ringCapacity - ringHead) ? toWrite : (ringCapacity - ringHead);
            memcpy(ringBuffer + ringHead, data, firstPart);
            if (toWrite > firstPart) {
                memcpy(ringBuffer, data + firstPart, toWrite - firstPart);
            }
            ringHead = (ringHead + toWrite) % ringCapacity;
            ringCount += toWrite;
        }
        xSemaphoreGive(ringMutex);
    }
}

size_t dequeueSpeakerAudio(uint8_t* out, size_t maxBytes) {
    if (!out || maxBytes < 2 || !ringBuffer || !ringMutex) return 0;
    size_t toRead = 0;
    if (xSemaphoreTake(ringMutex, pdMS_TO_TICKS(20)) == pdTRUE) {
        toRead = ringCount < maxBytes ? ringCount : maxBytes;
        toRead &= ~static_cast<size_t>(1);
        if (toRead > 0) {
            const size_t firstPart = (toRead <= ringCapacity - ringTail) ? toRead : (ringCapacity - ringTail);
            memcpy(out, ringBuffer + ringTail, firstPart);
            if (toRead > firstPart) {
                memcpy(out + firstPart, ringBuffer, toRead - firstPart);
            }
            ringTail = (ringTail + toRead) % ringCapacity;
            ringCount -= toRead;
        }
        xSemaphoreGive(ringMutex);
    }
    return toRead;
}

void speakerPlaybackTask(void*) {
    uint8_t chunk[1024];
    while (speakerTaskRunning) {
        if (speakerFlushRequested) {
            speakerFlushRequested = false;
            clearSpeakerQueue();
        }
        if (speakerReady) {
            const size_t bytes = dequeueSpeakerAudio(chunk, sizeof(chunk));
            if (bytes >= 2) {
                applySpeakerGain(reinterpret_cast<int16_t*>(chunk), bytes / sizeof(int16_t));
                size_t offset = 0;
                while (offset < bytes && speakerTaskRunning && !speakerFlushRequested && speakerReady) {
                    size_t written = 0;
                    const esp_err_t res = i2s_write(
                        SPEAKER_PORT, chunk + offset, bytes - offset, &written, pdMS_TO_TICKS(50));
                    if (res != ESP_OK) break;
                    offset += written;
                    if (written == 0) vTaskDelay(pdMS_TO_TICKS(5));
                }
                continue;
            }
        }
        vTaskDelay(pdMS_TO_TICKS(5));
    }
    speakerTaskHandle = nullptr;
    vTaskDelete(nullptr);
}

void setAmplifierEnabled(bool enabled) {
#ifdef DENISKA_I2S_SPK_SD_PIN
    // MAX98357A SD_MODE is active-high; LOW places the amplifier in shutdown.
    digitalWrite(DENISKA_I2S_SPK_SD_PIN, enabled ? HIGH : LOW);
#else
    (void)enabled;
#endif
}

void shutdownI2s() {
    clearRingBuffer();
    speakerTaskRunning = false;
    for (int i = 0; i < 40 && speakerTaskHandle != nullptr; ++i) {
        delay(10);
    }
    clearSpeakerQueue();
    if (speakerDriverInstalled) {
        i2s_driver_uninstall(SPEAKER_PORT);
        speakerDriverInstalled = false;
    }
    if (micDriverInstalled) {
        i2s_driver_uninstall(MIC_PORT);
        micDriverInstalled = false;
    }
    setAmplifierEnabled(false);
    micReady = false;
    speakerReady = false;
}

void onSocketEvent(WStype_t type, uint8_t* payload, size_t length) {
    if (type == WStype_CONNECTED) {
        socketConnected = true;
        Serial.println("Live voice WebSocket connected.");
    } else if (type == WStype_DISCONNECTED) {
        socketConnected = false;
        ++socketDisconnects;
        assistantSpeaking = false;
        micIgnoreUntil = 0;
        clearRingBuffer();
        clearSpeakerQueue();
        Serial.println("Live voice WebSocket disconnected.");
    } else if (type == WStype_BIN && speakerReady && payload && length > 0) {
        if (length % sizeof(int16_t) != 0) return;
        enqueueSpeakerAudio(payload, length);
    } else if (type == WStype_TEXT && payload && length > 0) {
        JsonDocument message;
        if (deserializeJson(message, payload, length)) return;
        const char* kind = message["type"] | "";
        if (strcmp(kind, "session_ready") == 0) {
            Serial.println("Voice session ready: PCM 16 kHz input / 24 kHz output.");
        } else if (strcmp(kind, "turn_processing") == 0 ||
                   strcmp(kind, "assistant_audio_start") == 0) {
            assistantSpeaking = true;
        } else if (strcmp(kind, "assistant_audio_end") == 0) {
            assistantSpeaking = false;
            micIgnoreUntil = millis() + 350;
        } else if (strcmp(kind, "interrupted") == 0) {
            clearRingBuffer();
            clearSpeakerQueue();
            assistantSpeaking = false;
            micIgnoreUntil = millis() + 200;
            Serial.println("Voice response interrupted.");
        } else if (strcmp(kind, "session_error") == 0 ||
                   strcmp(kind, "session_limit_reached") == 0) {
            clearRingBuffer();
            clearSpeakerQueue();
            assistantSpeaking = false;
            micIgnoreUntil = millis() + 200;
            Serial.println("Live voice session stopped by provider.");
        }
    }
}

bool installI2s() {
    if (micDriverInstalled && speakerDriverInstalled) return true;

    i2s_config_t mic = {};
    mic.mode = static_cast<i2s_mode_t>(I2S_MODE_MASTER | I2S_MODE_RX);
    mic.sample_rate = DENISKA_I2S_MIC_SAMPLE_RATE;
    mic.bits_per_sample = I2S_BITS_PER_SAMPLE_32BIT;
    mic.channel_format = I2S_CHANNEL_FMT_ONLY_LEFT;
    mic.communication_format = I2S_COMM_FORMAT_STAND_I2S;
    mic.intr_alloc_flags = 0;
    mic.dma_buf_count = 6;
    mic.dma_buf_len = SAMPLES_PER_CHUNK;
    mic.use_apll = false;
    mic.tx_desc_auto_clear = false;
    mic.fixed_mclk = 0;
    if (i2s_driver_install(MIC_PORT, &mic, 0, nullptr) != ESP_OK) return false;
    micDriverInstalled = true;

    i2s_pin_config_t micPins = {};
    micPins.bck_io_num = DENISKA_I2S_MIC_BCLK_PIN;
    micPins.ws_io_num = DENISKA_I2S_MIC_WS_PIN;
    micPins.data_out_num = I2S_PIN_NO_CHANGE;
    micPins.data_in_num = DENISKA_I2S_MIC_DATA_PIN;
    if (i2s_set_pin(MIC_PORT, &micPins) != ESP_OK) {
        shutdownI2s();
        return false;
    }

    i2s_config_t speaker = {};
    speaker.mode = static_cast<i2s_mode_t>(I2S_MODE_MASTER | I2S_MODE_TX);
    speaker.sample_rate = DENISKA_I2S_SPK_SAMPLE_RATE;
    speaker.bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT;
    speaker.channel_format = I2S_CHANNEL_FMT_ONLY_LEFT;
    speaker.communication_format = I2S_COMM_FORMAT_STAND_I2S;
    speaker.intr_alloc_flags = 0;
    speaker.dma_buf_count = 6;
    speaker.dma_buf_len = SAMPLES_PER_CHUNK;
    speaker.use_apll = false;
    speaker.tx_desc_auto_clear = true;
    speaker.fixed_mclk = 0;
    if (i2s_driver_install(SPEAKER_PORT, &speaker, 0, nullptr) != ESP_OK) {
        shutdownI2s();
        return false;
    }
    speakerDriverInstalled = true;

    i2s_pin_config_t speakerPins = {};
    speakerPins.bck_io_num = DENISKA_I2S_SPK_BCLK_PIN;
    speakerPins.ws_io_num = DENISKA_I2S_SPK_WS_PIN;
    speakerPins.data_out_num = DENISKA_I2S_SPK_DATA_PIN;
    speakerPins.data_in_num = I2S_PIN_NO_CHANGE;
    if (i2s_set_pin(SPEAKER_PORT, &speakerPins) != ESP_OK) {
        shutdownI2s();
        return false;
    }

    if (!ensureRingBuffer()) {
        shutdownI2s();
        return false;
    }
    clearRingBuffer();
    speakerFlushRequested = false;
    micReady = true;
    speakerReady = true;
    if (speakerTaskHandle == nullptr) {
        speakerTaskRunning = true;
        if (xTaskCreatePinnedToCore(
                speakerPlaybackTask, "deniska_audio_tx", 4096, nullptr, 2, &speakerTaskHandle, 1) != pdPASS) {
            speakerTaskRunning = false;
            shutdownI2s();
            return false;
        }
    }
    setAmplifierEnabled(true);
    Serial.println("I2S microphone and speaker enabled for the active voice session.");
    return true;
}

#if DENISKA_HAS_STARTUP_GREETING
bool installSpeakerForGreeting() {
#if defined(DENISKA_I2S_SPK_BCLK_PIN) && defined(DENISKA_I2S_SPK_WS_PIN) && defined(DENISKA_I2S_SPK_DATA_PIN)
    if (speakerDriverInstalled) return true;
    i2s_config_t speaker = {};
    speaker.mode = static_cast<i2s_mode_t>(I2S_MODE_MASTER | I2S_MODE_TX);
    speaker.sample_rate = DENISKA_STARTUP_GREETING_SAMPLE_RATE;
    speaker.bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT;
    speaker.channel_format = I2S_CHANNEL_FMT_ONLY_LEFT;
    speaker.communication_format = I2S_COMM_FORMAT_STAND_I2S;
    speaker.intr_alloc_flags = 0;
    speaker.dma_buf_count = 6;
    speaker.dma_buf_len = SAMPLES_PER_CHUNK;
    speaker.use_apll = false;
    speaker.tx_desc_auto_clear = true;
    speaker.fixed_mclk = 0;
    if (i2s_driver_install(SPEAKER_PORT, &speaker, 0, nullptr) != ESP_OK) return false;
    speakerDriverInstalled = true;

    i2s_pin_config_t pins = {};
    pins.bck_io_num = DENISKA_I2S_SPK_BCLK_PIN;
    pins.ws_io_num = DENISKA_I2S_SPK_WS_PIN;
    pins.data_out_num = DENISKA_I2S_SPK_DATA_PIN;
    pins.data_in_num = I2S_PIN_NO_CHANGE;
    if (i2s_set_pin(SPEAKER_PORT, &pins) != ESP_OK) {
        i2s_driver_uninstall(SPEAKER_PORT);
        speakerDriverInstalled = false;
        return false;
    }
    speakerReady = true;
    setAmplifierEnabled(true);
    return true;
#else
    Serial.println("Startup greeting skipped: speaker I2S pins are not configured.");
    return false;
#endif
}

int16_t decodeImaNibble(uint8_t nibble, int32_t& predictor, int& stepIndex) {
    static const int16_t stepTable[89] = {
        7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31,
        34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143,
        157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544,
        598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707,
        1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871,
        5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635,
        13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767
    };
    static const int8_t indexTable[16] = {
        -1, -1, -1, -1, 2, 4, 6, 8, -1, -1, -1, -1, 2, 4, 6, 8
    };
    const int step = stepTable[stepIndex];
    int difference = step >> 3;
    if (nibble & 1) difference += step >> 2;
    if (nibble & 2) difference += step >> 1;
    if (nibble & 4) difference += step;
    predictor += (nibble & 8) ? -difference : difference;
    if (predictor > 32767) predictor = 32767;
    if (predictor < -32768) predictor = -32768;
    stepIndex += indexTable[nibble & 0x0f];
    if (stepIndex < 0) stepIndex = 0;
    if (stepIndex > 88) stepIndex = 88;
    return static_cast<int16_t>(predictor);
}
#endif

bool parseServer(String& host, uint16_t& port, bool& secure) {
    String address = apiBase;
    secure = address.startsWith("https://");
    if (secure) address.remove(0, 8);
    else if (address.startsWith("http://")) address.remove(0, 7);
    else return false;

    const int slash = address.indexOf('/');
    if (slash >= 0) address = address.substring(0, slash);
    port = secure ? 443 : 80;
    const int colon = address.lastIndexOf(':');
    if (colon > 0) {
        port = static_cast<uint16_t>(address.substring(colon + 1).toInt());
        address = address.substring(0, colon);
    }
    host = address;
    return !host.isEmpty() && port > 0;
}

void connectSocket() {
    lastConnectAttempt = millis();
    String host;
    uint16_t port = 0;
    bool secure = false;
    if (!parseServer(host, port, secure)) {
        Serial.println("Live voice: invalid API base URL.");
        return;
    }
    if (secure) {
#ifdef DENISKA_SERVER_TLS_FINGERPRINT
        socket.beginSSL(host.c_str(), port, "/api/v1/voice/live", DENISKA_SERVER_TLS_FINGERPRINT);
#else
        socket.beginSslWithCA(host.c_str(), port, "/api/v1/voice/live", DENISKA_SERVER_ROOT_CA);
#endif
    } else {
        socket.begin(host.c_str(), port, "/api/v1/voice/live");
    }
    const String header = "X-Device-Token: " + currentToken + "\r\n";
    socket.setExtraHeaders(header.c_str());
    socket.setReconnectInterval(4000);
    socket.onEvent(onSocketEvent);
    socketStarted = true;
}

void captureAndSend() {
    if (!socketConnected || !micDriverInstalled) return;
    if (assistantSpeaking || ringBufferedBytes() > 0) {
        micIgnoreUntil = millis() + 350;
        return;
    }
    if (static_cast<int32_t>(millis() - micIgnoreUntil) < 0) return;
    int32_t raw[SAMPLES_PER_CHUNK];
    size_t bytesRead = 0;
    const esp_err_t result = i2s_read(MIC_PORT, raw, sizeof(raw), &bytesRead, 0);
    if (result != ESP_OK || bytesRead < sizeof(int32_t)) return;
    int16_t pcm[SAMPLES_PER_CHUNK];
    const size_t samples = bytesRead / sizeof(int32_t);
    for (size_t i = 0; i < samples; ++i) {
        pcm[i] = static_cast<int16_t>(raw[i] >> 16);
    }
    socket.sendBIN(reinterpret_cast<uint8_t*>(pcm), samples * sizeof(int16_t));
}
} // namespace

void begin(const char* apiBaseUrl) {
    apiBase = apiBaseUrl ? apiBaseUrl : "";
#ifdef DENISKA_I2S_SPK_SD_PIN
    pinMode(DENISKA_I2S_SPK_SD_PIN, OUTPUT);
#endif
    setAmplifierEnabled(false);
    Serial.println("Audio hardware held in standby until a live voice session starts.");
}

void playStartupGreeting() {
#if DENISKA_HAS_STARTUP_GREETING
    if (!installSpeakerForGreeting()) {
        Serial.println("Startup greeting could not initialize the speaker.");
        return;
    }

    constexpr size_t BLOCK = DENISKA_STARTUP_GREETING_BLOCK_ALIGN;
    constexpr size_t SAMPLES_PER_BLOCK = 1 + (BLOCK - 4) * 2;
    int16_t decodedSamples[SAMPLES_PER_BLOCK];
    size_t totalDecoded = 0;
    bool playbackOk = true;

    for (size_t offset = 0;
         offset + BLOCK <= DENISKA_STARTUP_GREETING_ADPCM_SIZE &&
         totalDecoded < DENISKA_STARTUP_GREETING_SAMPLE_COUNT;
         offset += BLOCK) {
        const uint8_t* block = DENISKA_STARTUP_GREETING_ADPCM + offset;
        int32_t predictor = static_cast<int16_t>(
            static_cast<uint16_t>(block[0]) |
            (static_cast<uint16_t>(block[1]) << 8));
        int stepIndex = block[2] > 88 ? 88 : block[2];
        size_t produced = 1;
        decodedSamples[0] = static_cast<int16_t>(predictor);

        for (size_t i = 4; i < BLOCK && produced < SAMPLES_PER_BLOCK; ++i) {
            decodedSamples[produced++] = decodeImaNibble(block[i] & 0x0f, predictor, stepIndex);
            if (produced < SAMPLES_PER_BLOCK) {
                decodedSamples[produced++] = decodeImaNibble(block[i] >> 4, predictor, stepIndex);
            }
        }

        size_t count = produced;
        const size_t remaining = DENISKA_STARTUP_GREETING_SAMPLE_COUNT - totalDecoded;
        if (count > remaining) count = remaining;
        applySpeakerGain(decodedSamples, count);
        size_t written = 0;
        const esp_err_t result = i2s_write(
            SPEAKER_PORT, decodedSamples, count * sizeof(int16_t),
            &written, pdMS_TO_TICKS(1000));
        if (result != ESP_OK || written != count * sizeof(int16_t)) {
            playbackOk = false;
            break;
        }
        totalDecoded += count;
    }

    // The Arduino-ESP32 legacy I2S driver used by this project does not expose
    // i2s_wait_tx_done(). Allow the final DMA audio to drain based on clip length.
    const uint32_t drainMs = static_cast<uint32_t>(
        (static_cast<uint64_t>(totalDecoded) * 1000ULL) /
        DENISKA_STARTUP_GREETING_SAMPLE_RATE);
    delay(drainMs + 40);
    setAmplifierEnabled(false);
    i2s_zero_dma_buffer(SPEAKER_PORT);
    i2s_driver_uninstall(SPEAKER_PORT);
    speakerDriverInstalled = false;
    speakerReady = false;

    if (playbackOk && totalDecoded == DENISKA_STARTUP_GREETING_SAMPLE_COUNT) {
        Serial.println("Bilingual English + Nepali startup greeting played.");
    } else {
        Serial.printf("Startup greeting playback incomplete (%u/%u samples).\n",
            static_cast<unsigned>(totalDecoded),
            static_cast<unsigned>(DENISKA_STARTUP_GREETING_SAMPLE_COUNT));
    }
#else
    Serial.println("Startup greeting audio is not embedded in this build.");
#endif
}

void update(bool provisioned, const String& deviceToken, bool sessionActive) {
    if (!provisioned || !sessionActive) {
        if (socketStarted) {
            socket.loop();
            if (activeRequested && socketConnected) socket.sendTXT("{\"type\":\"stop\"}");
            socket.disconnect();
        }
        socketStarted = false;
        socketConnected = false;
        activeRequested = false;
        shutdownI2s();
        WiFi.setSleep(true);
        return;
    }

    activeRequested = true;
    WiFi.setSleep(false);
    if (!micDriverInstalled || !speakerDriverInstalled) {
        if (lastI2sRetryAt != 0 && millis() - lastI2sRetryAt < 2000) return;
        lastI2sRetryAt = millis();
        if (!installI2s()) {
            Serial.println("I2S activation failed; retrying after a short delay.");
            shutdownI2s();
            return;
        }
        lastI2sRetryAt = 0;
    }

    if (deviceToken != currentToken) {
        if (socketStarted) socket.disconnect();
        currentToken = deviceToken;
        socketStarted = false;
        socketConnected = false;
    }
    if (socketStarted) socket.loop();
    if (!socketStarted && currentToken.length() > 0 &&
        (lastConnectAttempt == 0 || millis() - lastConnectAttempt >= 4000)) {
        connectSocket();
    }
    if (socketStarted) socket.loop();
    captureAndSend();
}

const char* microphoneStatus() { return micReady ? "ready" : "standby"; }
const char* speakerStatus() { return speakerReady ? "ready" : "standby"; }
const char* streamStatus() { return socketConnected ? "sending" : (activeRequested ? "connecting" : "idle"); }
uint32_t disconnectCount() { return socketDisconnects; }
} // namespace DeniskaAudio
