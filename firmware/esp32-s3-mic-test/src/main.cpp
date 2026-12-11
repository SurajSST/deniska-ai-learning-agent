#include <Arduino.h>
#include <driver/i2s.h>
#include <math.h>
#include <stdint.h>

namespace {
constexpr i2s_port_t MIC_I2S_PORT = I2S_NUM_0;
constexpr int PIN_I2S_BCLK = 4;
constexpr int PIN_I2S_WS = 5;
constexpr int PIN_I2S_DIN = 6;

constexpr uint32_t SAMPLE_RATE_HZ = 16000;
constexpr size_t STEREO_FRAMES_PER_READ = 128;

int32_t stereoSamples[STEREO_FRAMES_PER_READ * 2];
bool microphoneReady = false;

bool beginMicrophone() {
    const i2s_config_t config = {
        .mode = static_cast<i2s_mode_t>(I2S_MODE_MASTER | I2S_MODE_RX),
        .sample_rate = SAMPLE_RATE_HZ,
        .bits_per_sample = I2S_BITS_PER_SAMPLE_32BIT,
        .channel_format = I2S_CHANNEL_FMT_RIGHT_LEFT,
        .communication_format = I2S_COMM_FORMAT_I2S,
        .intr_alloc_flags = 0,
        .dma_buf_count = 8,
        .dma_buf_len = 64,
        .use_apll = false,
        .tx_desc_auto_clear = false,
        .fixed_mclk = 0
    };

    const i2s_pin_config_t pins = {
        .mck_io_num = I2S_PIN_NO_CHANGE,
        .bck_io_num = PIN_I2S_BCLK,
        .ws_io_num = PIN_I2S_WS,
        .data_out_num = I2S_PIN_NO_CHANGE,
        .data_in_num = PIN_I2S_DIN
    };

    esp_err_t result = i2s_driver_install(MIC_I2S_PORT, &config, 0, nullptr);
    if (result != ESP_OK) {
        Serial.printf("ERROR: i2s_driver_install failed: %d\n", result);
        return false;
    }

    result = i2s_set_pin(MIC_I2S_PORT, &pins);
    if (result != ESP_OK) {
        Serial.printf("ERROR: i2s_set_pin failed: %d\n", result);
        i2s_driver_uninstall(MIC_I2S_PORT);
        return false;
    }

    result = i2s_zero_dma_buffer(MIC_I2S_PORT);
    if (result != ESP_OK) {
        Serial.printf("ERROR: i2s_zero_dma_buffer failed: %d\n", result);
        i2s_driver_uninstall(MIC_I2S_PORT);
        return false;
    }

    return true;
}

void printAudioLevel(const int32_t* samples, size_t frameCount) {
    int64_t peak = 0;
    uint64_t sumSquares = 0;
    size_t validSamples = 0;

    // INMP441 L/R tied to GND selects the LEFT slot.
    // The microphone's 24-bit sample is carried in a 32-bit I2S slot.
    for (size_t frame = 0; frame < frameCount; ++frame) {
        const int32_t sample24 = samples[frame * 2] >> 8;
        const int64_t magnitude = sample24 < 0
            ? -static_cast<int64_t>(sample24)
            : static_cast<int64_t>(sample24);

        if (magnitude > peak) peak = magnitude;
        sumSquares += static_cast<uint64_t>(magnitude * magnitude);
        ++validSamples;
    }

    if (validSamples == 0) return;

    const uint32_t rms = static_cast<uint32_t>(
        sqrt(static_cast<double>(sumSquares) / validSamples)
    );

    Serial.printf("MIC OK | samples=%u | peak=%lld | rms=%u\n",
        static_cast<unsigned>(validSamples),
        static_cast<long long>(peak),
        static_cast<unsigned>(rms));
}
} // namespace

void setup() {
    Serial.begin(115200);
    delay(800);

    Serial.println();
    Serial.println("Deniska - INMP441 microphone-only test");
    Serial.println("I2S RX: BCLK=GPIO4, WS=GPIO5, DATA=GPIO6");
    Serial.println("INMP441 L/R=GND -> LEFT channel");
    Serial.println("16 kHz, 32-bit stereo slots; no audio is saved.");

    microphoneReady = beginMicrophone();
    if (microphoneReady) {
        Serial.println("I2S microphone initialized. Make a little sound near the mic.");
    }
}

void loop() {
    if (!microphoneReady) {
        delay(1000);
        return;
    }

    size_t bytesRead = 0;
    const esp_err_t result = i2s_read(
        MIC_I2S_PORT,
        stereoSamples,
        sizeof(stereoSamples),
        &bytesRead,
        portMAX_DELAY
    );

    if (result != ESP_OK) {
        Serial.printf("ERROR: i2s_read failed: %d\n", result);
        delay(250);
        return;
    }

    const size_t frameBytes = 2 * sizeof(int32_t);
    const size_t framesRead = bytesRead / frameBytes;

    if (framesRead > 0) {
        printAudioLevel(stereoSamples, framesRead);
    }
}
