# ESP32 Firmware — Gas Identifier

`esp32_gas_identifier.ino` reads the MQ2/MQ3/MQ135 sensor array and streams
one labelled line per second over USB Serial and Bluetooth Serial (SPP), in
the exact format the Python tools in this repository parse:

```
MQ2:905, MQ3:715, MQ135:221 => NORMAL
```

Baud rate: **115200** (matches `app/main.py` and `tools/serial_monitor.py`
defaults; keep both sides the same).

> **Preliminary label:** the label in the stream comes from simple
> per-sensor thresholds in the sketch. It is a preliminary on-device guess
> (and a convenient ground-truth tag while collecting the dataset under
> controlled exposure). **Final classification is done by the trained ML
> model** (Random Forest) in `app/main.py`. On-device TinyML inference is
> the project roadmap, not this sketch.

## Flashing

1. Install the Arduino IDE and the ESP32 board package
   (Boards Manager → "esp32" by Espressif).
2. Open `esp32_gas_identifier.ino`, select your ESP32 board and COM port.
3. Upload. Open Serial Monitor at 115200 baud — after the 60-second sensor
   warm-up you should see one reading line per second.
4. For Bluetooth: pair with the device named **ESP32-Gas-Identifier**, note
   its outgoing COM port, and point the Python side at it
   (`SERIAL_PORT=COMx python app/main.py`).

> BluetoothSerial (classic SPP) requires an **original ESP32**. ESP32-S3 /
> ESP32-C3 don't support classic Bluetooth — set `USE_BLUETOOTH` to `0` in
> the sketch and use USB serial (or move to BLE/Wi-Fi).

## Wiring

| Sensor | VCC | GND | Analog out → ESP32 pin |
|--------|-----|-----|------------------------|
| MQ2    | 5V  | GND | GPIO34 (via voltage divider) |
| MQ3    | 5V  | GND | GPIO35 (via voltage divider) |
| MQ135  | 5V  | GND | GPIO32 (via voltage divider) |

Pins are configurable at the top of the sketch (`MQ2_PIN`, `MQ3_PIN`,
`MQ135_PIN`). GPIO34/35 are input-only ADC1 pins — fine for analog reads
and free of ADC2/Wi-Fi conflicts.

### Important notes

- **Voltage divider required:** MQ modules run at 5V and their analog
  output can reach ~5V; ESP32 ADC pins are **3.3V max**. Put a divider
  (e.g. 10kΩ / 20kΩ) between each sensor's analog out and the ESP32 pin.
- **Warm-up / burn-in:** MQ sensors drift until the heater stabilises. The
  sketch waits 60 s before streaming; a brand-new sensor needs 24–48 hours
  of powered burn-in for stable readings.
- **Thresholds are tunable:** the preliminary-label thresholds
  (`MQ2_LPG_THRESHOLD` etc.) were chosen from this repo's dataset averages.
  Retune them if your divider ratio or sensors differ.
- TODO: add wiring diagram and setup photos.
