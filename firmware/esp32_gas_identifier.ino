/*
 * Sensor Fingerprinting-Based Gas Identification Using Artificial Intelligence
 * ---------------------------------------------------------------------------
 * ESP32 firmware: reads the MQ2 / MQ3 / MQ135 gas sensor array and streams
 * one labelled line per reading over USB Serial and Bluetooth Serial (SPP),
 * in the exact format the Python tools in this repository parse:
 *
 *     MQ2:905, MQ3:715, MQ135:221 => NORMAL
 *
 * IMPORTANT — preliminary label only:
 *   The label printed here comes from simple per-sensor thresholds and is a
 *   PRELIMINARY on-device guess (useful as a ground-truth tag while
 *   collecting the dataset under controlled exposure). Final gas
 *   classification is done by the trained ML model (Random Forest) in
 *   app/main.py, which learns the full three-sensor "fingerprint" pattern.
 *   On-device TinyML inference is the project roadmap, not this sketch.
 *
 * Hardware:
 *   MQ2   analog out -> GPIO34   (combustible gas / LPG / smoke)
 *   MQ3   analog out -> GPIO35   (alcohol vapour)
 *   MQ135 analog out -> GPIO32   (air quality / CO2 / NH3)
 *   Pins are configurable below. GPIO34/35 are input-only ADC1 pins, which
 *   is fine for analog reads and avoids ADC2/Wi-Fi conflicts.
 *
 *   WARNING: MQ modules are powered at 5V and their analog output can reach
 *   ~5V, but ESP32 ADC pins are 3.3V max. Use a voltage divider (e.g.
 *   10k/20k) on each analog output before the ESP32 pin.
 *
 * Notes:
 *   - MQ sensors need a warm-up / burn-in period; readings drift until the
 *     sensing element stabilises (see WARMUP_MS below; full burn-in for a
 *     new sensor can take 24-48 hours of powered operation).
 *   - BluetoothSerial (classic SPP) requires an original ESP32. ESP32-S3 /
 *     ESP32-C3 do not support classic Bluetooth — on those boards use USB
 *     serial only (set USE_BLUETOOTH to 0) or BLE/Wi-Fi instead.
 *   - Baud rate 115200 matches the Python dashboard/monitor defaults.
 */

#include "BluetoothSerial.h"

// ---------------- Configuration (edit to match your wiring) ----------------
#define USE_BLUETOOTH   1        // 1 = also stream over Bluetooth SPP
#define MQ2_PIN         34       // MQ2   analog out (via voltage divider)
#define MQ3_PIN         35       // MQ3   analog out (via voltage divider)
#define MQ135_PIN       32       // MQ135 analog out (via voltage divider)
#define BAUD_RATE       115200
#define WARMUP_MS       60000    // sensor warm-up before streaming (60 s)
#define SAMPLE_MS       1000     // one reading per second
#define SAMPLES_AVG     10       // ADC samples averaged per reading (noise)

// Preliminary-label thresholds (raw 12-bit ADC counts, 0-4095), chosen from
// the collected dataset's per-class averages: LPG spikes MQ2 (~3645),
// alcohol spikes MQ3 (~3735), CO2 spikes MQ135 (~3644), clean air stays low
// on all three. Tune these for your sensors/divider ratio.
#define MQ2_LPG_THRESHOLD     2500
#define MQ3_ALCOHOL_THRESHOLD 2800
#define MQ135_CO2_THRESHOLD   2000
// ---------------------------------------------------------------------------

#if USE_BLUETOOTH
BluetoothSerial SerialBT;
#endif

// Read one pin, averaging several ADC samples to reduce noise.
int readAveraged(int pin) {
  long sum = 0;
  for (int i = 0; i < SAMPLES_AVG; i++) {
    sum += analogRead(pin);
    delay(2);
  }
  return (int)(sum / SAMPLES_AVG);
}

// Preliminary threshold label. Each sensor's reading is normalised by its
// threshold; the gas whose sensor exceeds its threshold by the largest
// factor wins. If none exceeds, the air is treated as NORMAL.
// (Final classification = ML model on the Python side, see header comment.)
const char* preliminaryLabel(int mq2, int mq3, int mq135) {
  float lpgScore     = (float)mq2   / MQ2_LPG_THRESHOLD;
  float alcoholScore = (float)mq3   / MQ3_ALCOHOL_THRESHOLD;
  float co2Score     = (float)mq135 / MQ135_CO2_THRESHOLD;

  float best = 1.0;  // must exceed its threshold to be labelled a gas
  const char* label = "NORMAL";
  if (lpgScore > best)     { best = lpgScore;     label = "LPG"; }
  if (alcoholScore > best) { best = alcoholScore; label = "ALCOHOL"; }
  if (co2Score > best)     { best = co2Score;     label = "CO2"; }
  return label;
}

void setup() {
  Serial.begin(BAUD_RATE);
  analogReadResolution(12);  // 0-4095, matches the dataset's ADC range

#if USE_BLUETOOTH
  SerialBT.begin("ESP32-Gas-Identifier");  // Bluetooth device name to pair
#endif

  // MQ sensor warm-up: heater must stabilise before readings mean anything.
  Serial.println("Warming up MQ sensors...");
#if USE_BLUETOOTH
  SerialBT.println("Warming up MQ sensors...");
#endif
  delay(WARMUP_MS);
  Serial.println("Warm-up complete. Streaming readings.");
}

void loop() {
  int mq2   = readAveraged(MQ2_PIN);
  int mq3   = readAveraged(MQ3_PIN);
  int mq135 = readAveraged(MQ135_PIN);

  const char* label = preliminaryLabel(mq2, mq3, mq135);

  // Exact format parsed by tools/collect_data.py and app/main.py:
  //   MQ2:905, MQ3:715, MQ135:221 => NORMAL
  char line[64];
  snprintf(line, sizeof(line), "MQ2:%d, MQ3:%d, MQ135:%d => %s",
           mq2, mq3, mq135, label);

  Serial.println(line);
#if USE_BLUETOOTH
  SerialBT.println(line);
#endif

  delay(SAMPLE_MS);
}
