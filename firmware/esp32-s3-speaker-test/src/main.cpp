#include <Arduino.h>
#include <driver/i2s.h>
#include <math.h>
#include <stdint.h>

namespace {
constexpr i2s_port_t SPEAKER_I2S_PORT = I2S_NUM_1;
constexpr int PIN_I2S_BCLK = 15;
constexpr int PIN_I2S_WS = 16;
constexpr int PIN_I2S_DOUT = 17;

constexpr uint32_t SAMPLE_RATE_HZ = 16000;
constexpr float TONE_FREQUENCY_HZ = 440.0f;
constexpr int16_t TONE_AMPLITUDE = 1200; // Very low initial digital level.
constexpr size_t FRAMES_PER_WRITE = 256;
constexpr uint32_t TONE_DURATION_MS = 1000;

int16_t stereoSamples[FRAMES_PER_WRITE * 2];
bool speakerReady = false;

bool beginSpeaker() {
    const i2s_config_t config = {
        .mode = static_cast<i2s_mode_t>(I2S_MODE_MASTER | I2S_MODE_TX),
        .sample_rate = SAMPLE_RATE_HZ,
        .bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT,
        .channel_format = I2S_CHANNEL_FMT_RIGHT_LEFT,
        .communication_format = I2S_COMM_FORMAT_I2S,
        .intr_alloc_flags = 0,
        .dma_buf_count = 8,
        .dma_buf_len = 64,
        .use_apll = false,
        .tx_desc_auto_clear = true,
        .fixed_mclk = 0
    };

    const i2s_pin_config_t pins = {
        .mck_io_num = I2S_PIN_NO_CHANGE,
        .bck_io_num = PIN_I2S_BCLK,
        .ws_io_num = PIN_I2S_WS,
        .data_out_num = PIN_I2S_DOUT,
        .data_in_num = I2S_PIN_NO_CHANGE
    };

    esp_err_t result = i2s_driver_install(SPEAKER_I2S_PORT, &config, 0, nullptr);
    if (result != ESP_OK) {
        Serial.printf("ERROR: i2s_driver_install failed: %d\n", result);
        return false;
    }

    result = i2s_set_pin(SPEAKER_I2S_PORT, &pins);
    if (result != ESP_OK) {
        Serial.printf("ERROR: i2s_set_pin failed: %d\n", result);
        i2s_driver_uninstall(SPEAKER_I2S_PORT);
        return false;
    }

    result = i2s_zero_dma_buffer(SPEAKER_I2S_PORT);
    if (result != ESP_OK) {
        Serial.printf("ERROR: i2s_zero_dma_buffer failed: %d\n", result);
        i2s_driver_uninstall(SPEAKER_I2S_PORT);
        return false;
    }

    return true;
}

bool playOneToneBurst() {
    const size_t totalFrames =
        static_cast<size_t>(SAMPLE_RATE_HZ * TONE_DURATION_MS / 1000);
    size_t generatedFrames = 0;

    while (generatedFrames < totalFrames) {
        const size_t framesThisWrite =
            (totalFrames - generatedFrames < FRAMES_PER_WRITE)
                ? totalFrames - generatedFrames
                : FRAMES_PER_WRITE;

        for (size_t frame = 0; frame < framesThisWrite; ++frame) {
            const float sampleIndex =
                static_cast<float>(generatedFrames + frame);
            const float phase =
                2.0f * PI * TONE_FREQUENCY_HZ * sampleIndex / SAMPLE_RATE_HZ;
            const int16_t sample =
                static_cast<int16_t>(sinf(phase) * TONE_AMPLITUDE);

            // Duplicate mono tone into both I2S slots.
            stereoSamples[frame * 2] = sample;
            stereoSamples[frame * 2 + 1] = sample;
        }

        size_t bytesWritten = 0;
        const size_t bytesToWrite =
            framesThisWrite * 2 * sizeof(int16_t);
        const esp_err_t result = i2s_write(
            SPEAKER_I2S_PORT,
            stereoSamples,
            bytesToWrite,
            &bytesWritten,
            pdMS_TO_TICKS(1000)
        );

        if (result != ESP_OK || bytesWritten != bytesToWrite) {
            Serial.printf(
                "ERROR: I2S write failed: code=%d, bytes=%u/%u\n",
                result,
                static_cast<unsigned>(bytesWritten),
                static_cast<unsigned>(bytesToWrite)
            );
            i2s_zero_dma_buffer(SPEAKER_I2S_PORT);
            return false;
        }

        generatedFrames += framesThisWrite;
    }

    i2s_zero_dma_buffer(SPEAKER_I2S_PORT);
    return true;
}
} // namespace

void setup() {
    Serial.begin(115200);
    delay(800);

    Serial.println();
    Serial.println("Deniska - MAX98357A speaker-only test");
    Serial.println("I2S TX: BCLK=GPIO15, WS/LRC=GPIO16, DATA=GPIO17");
    Serial.println("No microphone, Wi-Fi, cloud, servo, or audio recording.");
    Serial.println("Output is OFF at startup.");
    Serial.println("Send 't' then Enter for one 1-second, low-level 440 Hz tone.");

    speakerReady = beginSpeaker();
    if (speakerReady) {
        Serial.println("Speaker I2S initialized. Waiting for command 't'.");
    } else {
        Serial.println("Speaker initialization failed; output remains disabled.");
    }
}

void loop() {
    while (Serial.available() > 0) {
        const char command = static_cast<char>(Serial.read());
        if (command == 't' || command == 'T') {
            if (!speakerReady) {
                Serial.println("Test unavailable: I2S speaker is not initialized.");
                continue;
            }

            Serial.println("Playing one low-level tone burst...");
            if (playOneToneBurst()) {
                Serial.println("Tone burst complete.");
            }
        } else if (command == '?' || command == 'h' || command == 'H') {
            Serial.println("Commands: t = one 1-second low-level tone; ? = help.");
        }
    }

    delay(10);
}
