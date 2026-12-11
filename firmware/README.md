# Deniska firmware

Active hardware target: **ESP32-S3 main controller + ESP32-CAM camera controller**.
The Raspberry Pi firmware path is not part of the active hardware plan.

## Power-management behavior

- ESP32-S3 stores Wi-Fi SSID/password in NVS and uses Wi-Fi modem sleep when connected.
- BLE provisioning is stopped after the board is claimed. If Wi-Fi is lost, the S3 retries Wi-Fi independently; BLE is enabled only after the first reconnect window expires.
- The S3 sends stored Wi-Fi credentials to the camera over a direct UART link. ESP32-CAM does not need a separate Wi-Fi password in its local secrets file.
- ESP32-CAM keeps its Wi-Fi link available with modem sleep enabled. The camera sensor is initialized only for /stream or /capture, then deinitialized after 15 seconds without a camera request.
- Continuous JPEG uploads to the backend are disabled. Camera frames are served live from RAM and are not written to flash or uploaded by this firmware.
- INMP441/MAX98357A I2S drivers are installed only during an active voice session and uninstalled when the session ends. The MAX98357A shutdown pin is optional and can be enabled in local hardware_config.h.

## ESP32-S3 ↔ ESP32-CAM UART wiring

Default firmware pins (change both firmware sides together if your PCB uses other pins):

| ESP32-S3 main board | ESP32-CAM |
|---|---|
| GPIO18 TX | GPIO13 RX |
| GPIO8 RX | GPIO14 TX |
| GND | GND |

Use 3.3 V UART logic and a common ground. Do not connect the two boards' 5 V pins together as a signal. Power each board using its suitable regulated supply. GPIO13/GPIO14 are commonly used by the camera board's microSD interface; this firmware does not use microSD.

The S3 transmits a newline-delimited JSON wifi_config message every 10 seconds. The camera only restarts its Wi-Fi association when credentials change or its retry timer expires.

## Optional amplifier shutdown wiring

The example S3 hardware configuration reserves GPIO7 as DENISKA_I2S_SPK_SD_PIN. Connect MAX98357A SD/SD_MODE to GPIO7 and copy the updated hardware_config.example.h into your ignored local hardware_config.h to enable active-high amplifier control (LOW = shutdown). If this pin is not connected/configured, stopping I2S clocks still reduces activity, but the amplifier is not explicitly shut down by GPIO.

The INMP441 has no software power-enable pin in the current wiring. Uninstalling I2S stops its clock/data activity, but the microphone module itself remains powered unless a separate hardware load switch is added.

## Local-only configuration

- Copy firmware/esp32-s3/include/secrets.example.h to secrets.h.
- Copy firmware/esp32-s3/include/hardware_config.example.h to hardware_config.h.
- Keep the verified camera pin map in firmware/esp32-cam/include/camera_pins.local.h.
- The local secrets and pin-map files are git-ignored and must not be committed.

## Build

Run the two PlatformIO environments from the repository root:

```powershell
pio run -d firmware/esp32-s3 -e deniska_s3
pio run -d firmware/esp32-cam -e deniska_cam
```

Hardware validation still requires checking the actual board pinout, UART wiring, camera sensor, Wi-Fi reconnect behavior, and power draw with a meter.
