# Deniska firmware

Active hardware target: **ESP32-S3 main controller + ESP32-CAM camera controller**.
The Raspberry Pi firmware path is not part of the active hardware plan.

## Power-management behavior

- ESP32-S3 stores Wi-Fi SSID/password in NVS and uses Wi-Fi modem sleep when connected.
- BLE provisioning is stopped after the board is claimed. If Wi-Fi is lost, the S3 retries Wi-Fi independently; BLE is enabled only after the first reconnect window expires.
- The S3 sends stored Wi-Fi credentials and the paired server connection details to the camera over a direct UART link. ESP32-CAM does not keep a separate Wi-Fi password or device token in flash.
- ESP32-CAM keeps its Wi-Fi link available with modem sleep enabled. The camera sensor is initialized only for /stream or /capture, then deinitialized after 15 seconds without a camera request.
- Camera upload is off until an authenticated `camera_start` command arrives through the S3. While active, ESP32-CAM sends one bounded JPEG frame per second over verified HTTPS; the backend keeps only the latest frame in process memory for the live view. The device does not record or save frames.
- INMP441/MAX98357A I2S drivers are installed only during an active voice session and uninstalled when the session ends. The MAX98357A shutdown pin is optional and can be enabled in local hardware_config.h.

## ESP32-S3 ↔ ESP32-CAM UART wiring

UART pins verified against the connected ESP32-CAM board labels:

| ESP32-S3 main board | ESP32-CAM |
|---|---|
| GPIO1 TX | U0R / GPIO3 RX |
| GPIO2 RX | U0T / GPIO1 TX |
| GND | GND |

Use 3.3 V UART logic and a common ground. Do not connect the two boards' 5 V pins together as a signal. Power each board using its suitable regulated supply. The ESP32-CAM U0R/U0T pins share its USB programming adapter's UART: after uploading the camera firmware, disconnect the camera USB data cable before enabling this S3 UART link. The camera's separate power supply can remain connected. This avoids the USB adapter and S3 both driving the camera RX line.

The S3 sends a newline-delimited JSON `wifi_config` message at boot, before playing the existing greeting, and repeats it every 10 seconds. It sends the Wi-Fi name/password saved through the S3 setup page, so the separately powered camera joins the same Wi-Fi automatically. The camera only restarts its Wi-Fi association when credentials change or its retry timer expires. If the S3 has no saved SSID, it sends a credential-free `camera_status` probe so the UART path can still be checked.

The S3 also sends the configured API base URL, paired device ID/token, and camera ID in that UART message. Those values remain in camera RAM and are not printed or saved. The camera uses the paired S3 identity to authenticate its transient frame uploads.

## PC serial ports

Each board uses its own USB serial COM port for firmware upload. These COM numbers are separate from the GPIO UART wiring listed above. The 2026-12-11 check identified the ESP32-CAM on `COM3` (CH340) and the ESP32-S3 on `COM8` (FTDI); both chip identities were confirmed read-only before the earlier firmware upload. The current S3/CAM builds compile but have not been installed: COM3 enumerates but did not return serial data, and the owner reports the camera reset button is damaged. No NVS erase occurred; the approved greeting header, audio archive, and hardware settings are preserved. A previous CAM startup crashed because it started its HTTP server before Wi-Fi initialized; the current firmware delays that server until the S3-provided Wi-Fi connects. Live UART verification requires unplugging the camera USB data cable as described above.

## Setup without a PC cable

- For Wi-Fi changes, join the S3's protected `DENISKA-SETUP` network from a phone and use its local setup page. This does not require USB.
- Once paired and online, the signed-in student device page can remotely start/stop the camera and open its transient live view through the server.
- A secure remote firmware updater is not implemented yet. New firmware code changes still require a one-time USB upload to the identified board; routine Wi-Fi setup and available runtime controls do not.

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
