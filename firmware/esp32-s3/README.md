# Deniska ESP32-S3 firmware

## Server communication

The ESP32-S3 communicates with the Deniska backend over verified HTTPS. The backend URL is configured separately from Wi-Fi credentials in the local-only `include/secrets.h` file:

```cpp
#define DENISKA_API_BASE_URL "https://deniska-learning-api-92ot.onrender.com"
```

Copy `include/secrets.example.h` to `include/secrets.h` on the development computer. Never commit `secrets.h`. Wi-Fi SSID/password and the per-device token are provisioned at runtime and stored in ESP32 NVS; they are not compiled into firmware.

TLS certificate verification uses the Let's Encrypt ISRG Root X1 CA in `include/server_root_ca.h`. The provisioning module synchronizes system time with NTP before allowing authenticated HTTPS requests. Do not replace certificate validation with `setInsecure()`.

## Two-way protocol

- **ESP32-S3 → backend:** authenticated device heartbeat every 30 seconds, including firmware version, Wi-Fi RSSI, and peripheral status.
- **Backend → ESP32-S3:** authenticated session-state polling every 5 seconds and queued command polling every 3 seconds.
- **ESP32-S3 → backend:** command acknowledgement with completion status and result payload.
- All device requests use the `X-Device-Token` header. The backend stores only a hash of the long-lived device token.

The student device page provides a **Test two-way connection** action. It queues a `get_status` command, waits for the board to receive it, and confirms success only after the board's acknowledgement reaches the backend and is returned to the signed-in owner.

## First-time setup

1. Copy `include/secrets.example.h` to local `include/secrets.h` and confirm the HTTPS backend URL.
2. Copy `include/hardware_config.example.h` to local `include/hardware_config.h`.
3. Build and flash the `deniska_s3` PlatformIO environment.
4. On the phone, open **Settings → Wi-Fi** and join **`DENISKA-SETUP`** (2.4 GHz). The WPA2 setup password is **`DeniskaSetup`**.
5. Open `http://192.168.4.1` if the phone does not automatically show the captive setup page. Select the home **2.4 GHz** network and enter its password. This Wi-Fi setup does not require the Deniska web app.
6. `DENISKA-SETUP` stays available for local Wi-Fi maintenance even after the board joins the home router. Reconnect to it from phone Wi-Fi Settings whenever you need to change networks.
7. After Wi-Fi is connected, account ownership/claiming is a separate step and still uses the encrypted `Deniska-S3-SETUP` BLE service from the Deniska account workflow.
6. Wait for the device to claim its one-time pairing authorization and appear online, then run **Test two-way connection**.

Render Free services may sleep when idle. The first request after inactivity can take longer while the backend wakes. Live voice remains disabled unless a genuinely no-cost provider path is separately verified.
