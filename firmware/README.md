# ESP32 Firmware

> ⚠️ **TODO:** The ESP32 firmware sketch (`.ino` / PlatformIO project) has not
> been added to this repository yet. Add it here (for example
> `firmware/esp32_gas_detection/esp32_gas_detection.ino`) along with wiring
> photos and a circuit diagram.

## Expected behaviour of the firmware

1. Read the three gas sensors through the ESP32 ADC (12-bit, values 0–4095):
   - **MQ2** — combustible gas / LPG / smoke
   - **MQ3** — alcohol vapour
   - **MQ135** — air quality / CO2 / NH3
2. Stream one line per reading over Bluetooth serial (SPP) — and/or USB
   serial — in exactly this format, which the Python tools parse:

   ```
   MQ2:905, MQ3:715, MQ135:221 => NORMAL
   ```

   The text after `=>` is the ground-truth label for dataset collection
   (`NORMAL`, `LPG`, `CO2`, or `ALCOHOL`). During data collection this label
   is set according to the gas the sensors are exposed to.
3. Baud rate: match the Python side (`SERIAL_BAUD`, default 115200 for the
   dashboard/monitor; the dataset collector originally used 9600 — keep both
   sides the same).

## Wiring (to be filled in)

| Sensor | VCC | GND | Analog out → ESP32 pin |
|--------|-----|-----|------------------------|
| MQ2    | 5V  | GND | TODO (e.g. GPIO34)     |
| MQ3    | 5V  | GND | TODO (e.g. GPIO35)     |
| MQ135  | 5V  | GND | TODO (e.g. GPIO32)     |

Notes to add with the sketch:

- MQ sensors need a warm-up / burn-in period before readings stabilise.
- MQ modules output up to 5V; the ESP32 ADC pins are 3.3V — use a voltage
  divider on each analog output and note the divider values here.
- Photos of the setup and a circuit diagram.
