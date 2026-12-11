#include "peripherals.h"

#include <Arduino.h>

#if __has_include("hardware_config.h")
#include "hardware_config.h"
#endif

#if defined(DENISKA_LCD_ENABLED)
#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#ifndef DENISKA_LCD_SDA_PIN
#error "LCD enabled but DENISKA_LCD_SDA_PIN is not configured"
#endif
#ifndef DENISKA_LCD_SCL_PIN
#error "LCD enabled but DENISKA_LCD_SCL_PIN is not configured"
#endif
#ifndef DENISKA_LCD_I2C_ADDRESS
#error "LCD enabled but DENISKA_LCD_I2C_ADDRESS is not configured"
#endif
LiquidCrystal_I2C deniskaLcd(DENISKA_LCD_I2C_ADDRESS, 20, 4);
#endif

#if defined(DENISKA_SERVO_ENABLED)
#include <ESP32Servo.h>
#ifndef DENISKA_SERVO_PIN
#error "Servo enabled but DENISKA_SERVO_PIN is not configured"
#endif
#ifndef DENISKA_SERVO_MIN_DEG
#error "Define verified DENISKA_SERVO_MIN_DEG"
#endif
#ifndef DENISKA_SERVO_MAX_DEG
#error "Define verified DENISKA_SERVO_MAX_DEG"
#endif
#ifndef DENISKA_SERVO_CLOSED_DEG
#error "Define mechanically tested DENISKA_SERVO_CLOSED_DEG"
#endif
#ifndef DENISKA_SERVO_RELEASE_DEG
#error "Define mechanically tested DENISKA_SERVO_RELEASE_DEG"
#endif
#ifndef DENISKA_SERVO_PREOPEN_MS
#define DENISKA_SERVO_PREOPEN_MS 300
#endif
#ifndef DENISKA_SERVO_RELEASE_MS
#define DENISKA_SERVO_RELEASE_MS 650
#endif
#ifndef DENISKA_SERVO_COOLDOWN_MS
#define DENISKA_SERVO_COOLDOWN_MS 1500
#endif
static_assert(DENISKA_SERVO_MIN_DEG >= 0, "Servo minimum angle must be >= 0");
static_assert(DENISKA_SERVO_MAX_DEG <= 180, "Servo maximum angle must be <= 180");
static_assert(DENISKA_SERVO_MIN_DEG < DENISKA_SERVO_MAX_DEG, "Invalid servo angle range");
static_assert(DENISKA_SERVO_CLOSED_DEG >= DENISKA_SERVO_MIN_DEG &&
              DENISKA_SERVO_CLOSED_DEG <= DENISKA_SERVO_MAX_DEG,
              "Closed position is outside configured servo limits");
static_assert(DENISKA_SERVO_RELEASE_DEG >= DENISKA_SERVO_MIN_DEG &&
              DENISKA_SERVO_RELEASE_DEG <= DENISKA_SERVO_MAX_DEG,
              "Release position is outside configured servo limits");
static_assert(DENISKA_SERVO_CLOSED_DEG != DENISKA_SERVO_RELEASE_DEG,
              "Closed and release positions must differ");
Servo deniskaServo;
#endif

namespace DeniskaPeripherals {
namespace {
bool initialized = false;
#if defined(DENISKA_SERVO_ENABLED)
enum class DispenseState : uint8_t { Idle, PreOpen, Releasing, Cooldown };
DispenseState dispenseState = DispenseState::Idle;
unsigned long dispenseDeadline = 0;
#endif
}

void begin() {
#if defined(DENISKA_LCD_ENABLED)
    Wire.begin(DENISKA_LCD_SDA_PIN, DENISKA_LCD_SCL_PIN);
    deniskaLcd.init();
    deniskaLcd.backlight();
    deniskaLcd.clear();
    deniskaLcd.setCursor(0, 0);
    deniskaLcd.print("Deniska AI");
    deniskaLcd.setCursor(0, 1);
    deniskaLcd.print("Starting...");
    Serial.println("LCD initialized.");
#else
    Serial.println("LCD driver compiled but disabled: verified pin map/config required.");
#endif

#if defined(DENISKA_SERVO_ENABLED)
    deniskaServo.setPeriodHertz(50);
    deniskaServo.attach(DENISKA_SERVO_PIN, 500, 2500);
    Serial.println("MG996R dispenser servo attached; waiting for explicit command.");
#else
    Serial.println("MG996R dispenser disabled: configure verified GPIO, power and handle positions.");
#endif
    initialized = true;
}

void update() {
#if defined(DENISKA_SERVO_ENABLED)
    if (!initialized) return;
    const unsigned long now = millis();
    if (dispenseState == DispenseState::PreOpen && now >= dispenseDeadline) {
        deniskaServo.write(DENISKA_SERVO_RELEASE_DEG);
        dispenseState = DispenseState::Releasing;
        dispenseDeadline = now + DENISKA_SERVO_RELEASE_MS;
        Serial.println("Dispenser: release position.");
    } else if (dispenseState == DispenseState::Releasing && now >= dispenseDeadline) {
        deniskaServo.write(DENISKA_SERVO_CLOSED_DEG);
        dispenseState = DispenseState::Cooldown;
        dispenseDeadline = now + DENISKA_SERVO_COOLDOWN_MS;
        Serial.println("Dispenser: returned to closed position.");
    } else if (dispenseState == DispenseState::Cooldown && now >= dispenseDeadline) {
        dispenseState = DispenseState::Idle;
        Serial.println("Dispenser ready.");
    }
#endif
}

void setStatus(const char* line1, const char* line2) {
#if defined(DENISKA_LCD_ENABLED)
    if (!initialized) return;
    deniskaLcd.clear();
    deniskaLcd.setCursor(0, 0);
    deniskaLcd.print(line1 ? line1 : "");
    deniskaLcd.setCursor(0, 1);
    deniskaLcd.print(line2 ? line2 : "");
#else
    (void)line1;
    (void)line2;
#endif
}

bool setServoAngle(int angle) {
#if defined(DENISKA_SERVO_ENABLED)
    if (!initialized || dispenseState != DispenseState::Idle) return false;
    if (angle < DENISKA_SERVO_MIN_DEG || angle > DENISKA_SERVO_MAX_DEG) return false;
    deniskaServo.write(angle);
    return true;
#else
    (void)angle;
    return false;
#endif
}

bool startRewardDispense() {
#if defined(DENISKA_SERVO_ENABLED)
    if (!initialized || dispenseState != DispenseState::Idle) return false;
    deniskaServo.write(DENISKA_SERVO_CLOSED_DEG);
    dispenseState = DispenseState::PreOpen;
    dispenseDeadline = millis() + DENISKA_SERVO_PREOPEN_MS;
    Serial.println("Dispenser: closing/arming handle.");
    return true;
#else
    Serial.println("Dispenser command rejected: servo is disabled in hardware_config.h.");
    return false;
#endif
}

bool isRewardDispensing() {
#if defined(DENISKA_SERVO_ENABLED)
    return dispenseState != DispenseState::Idle;
#else
    return false;
#endif
}
} // namespace DeniskaPeripherals
