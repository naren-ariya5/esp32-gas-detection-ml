# Sensor Fingerprinting-Based Gas Identification Using Artificial Intelligence

An **Electronic Nose (E-Nose)** system that identifies gases from the
distinct response patterns — "sensor fingerprints" — of a multi-gas sensor
array, classified with machine learning.

> **Final-year team project** — B.E. Electronics and Communication
> Engineering, **Mahendra College of Engineering, Salem** (affiliated to
> Anna University), April 2026.

![Python](https://img.shields.io/badge/Python-3.10+-blue)
![Flask](https://img.shields.io/badge/Flask-dashboard-black)
![scikit-learn](https://img.shields.io/badge/scikit--learn-RandomForest-orange)
![ESP32](https://img.shields.io/badge/ESP32-MQ2%20%7C%20MQ3%20%7C%20MQ135-green)

## Abstract / Overview

Hazardous gas leaks — LPG in homes, toxic gases in industry — need fast,
low-cost detection. Single gas sensors are cross-sensitive: one sensor
responds to many gases, so it cannot reliably say *which* gas is present.

This project solves that with **sensor fingerprinting**: an array of three
MQ gas sensors (**MQ2, MQ3, MQ135**) each responds differently to each gas,
so every gas produces a distinct pattern across the three sensors. An
**ESP32** reads the array and streams the readings over Bluetooth/Wi-Fi to
an AI classification pipeline that identifies the gas in real time and
raises alerts on a dashboard. The system is portable, low-cost and
scalable, targeting **domestic, industrial and smart-city safety**
applications.

**Implemented gas classes** (the labelled dataset and trained model):
`NORMAL` (clean air), `LPG`, `CO2`, and `ALCOHOL` vapours. Other hazardous
gases discussed in the project report (methane, carbon monoxide, smoke) are
part of the design's target scope and **future work** — they are not in the
current dataset/model.

## Team

| Member | |
|--------|--|
| **Naren Ariya S** | Team member / developer |
| Devasridharan K M | Team member |
| Deva Suriya S | Team member |
| Hari S | Team member |

**Project guide:** Mrs. K. Jayanthi, Assistant Professor, Department of ECE,
Mahendra College of Engineering, Salem.

### My role

**Naren Ariya S** — team member and developer on the project: sensor
interfacing with the ESP32, the Bluetooth serial data pipeline, labelled
dataset collection from the sensor array, ML model training/evaluation, and
the Flask real-time dashboard in this repository.

## System architecture

```
 MQ2 ──┐
 MQ3 ──┼──► ESP32 (ADC read + preliminary label)
 MQ135─┘        │  Bluetooth serial / Wi-Fi
                ▼  "MQ2:905, MQ3:715, MQ135:221 => NORMAL"
        Python application
                │
                ├──► Dataset collection  (tools/collect_data.py)
                ├──► ML training         (tools/train_model.py)
                └──► Flask dashboard     (app/main.py)
                     live values · prediction · confidence ·
                     alerts · charts · JSON API
```

1. The ESP32 reads the three MQ sensors (12-bit ADC, 0–4095) — firmware in
   [`firmware/esp32_gas_identifier.ino`](firmware/esp32_gas_identifier.ino).
2. It streams one labelled line per reading over Bluetooth serial (and USB
   serial) at 115200 baud. The on-device label is a simple threshold-based
   *preliminary* label; final classification is done by the ML model.
3. `tools/collect_data.py` records those lines into the labelled dataset.
4. `tools/train_model.py` trains/evaluates the classifiers.
5. `app/main.py` serves the dashboard, predicting the gas type in real time
   and raising threshold alerts.

### Implemented vs. design / future scope

Being precise about what this repository contains:

| Item | Status |
|------|--------|
| ESP32 + MQ2/MQ3/MQ135 sensing, Bluetooth serial streaming | ✅ Implemented (firmware sketch in `firmware/`) |
| Labelled dataset (3,612 samples), ML classification in Python (Random Forest / Decision Tree) | ✅ Implemented |
| Flask real-time dashboard + JSON API, demo mode for hosting | ✅ Implemented |
| TinyML on-device inference on the ESP32 | 📐 Project-report design / roadmap — current ML runs in Python, not yet on the microcontroller |
| Wi-Fi cloud dashboard + mobile alerts | 📐 Roadmap — current link is Bluetooth serial to a local/hosted dashboard |
| Methane / CO / smoke classes | 📐 Future scope — current classes: NORMAL, LPG, CO2, ALCOHOL |

## Hardware

| Component | Purpose |
|-----------|---------|
| ESP32 | Reads sensors, streams data over Bluetooth serial |
| MQ2 | Combustible gas / LPG / smoke detection |
| MQ3 | Alcohol vapour detection |
| MQ135 | Air quality / CO2 / NH3 detection |

Wiring, pin mapping and firmware notes: [`firmware/README.md`](firmware/README.md).

## Dataset

`data/gas_dataset.csv` — **3,612 labelled samples** collected from the real
sensors, with raw ADC values for MQ2/MQ3/MQ135:

| Label | Samples | Avg MQ2 | Avg MQ3 | Avg MQ135 |
|-------|--------:|--------:|--------:|----------:|
| NORMAL | 2,951 | 949 | 1,425 | 327 |
| ALCOHOL | 367 | 1,189 | 3,735 | 997 |
| CO2 | 162 | 1,146 | 1,665 | 3,644 |
| LPG | 132 | 3,645 | 1,745 | 450 |

Each gas produces a distinct sensor fingerprint (e.g. LPG spikes MQ2,
alcohol spikes MQ3, CO2 spikes MQ135) — exactly the pattern the classifier
learns. The dataset is imbalanced (mostly NORMAL), so evaluation uses a
stratified split and per-class metrics, not accuracy alone.

## ML approach

- Features: the three raw ADC readings (`MQ2`, `MQ3`, `MQ135`).
- Models compared in `tools/train_model.py`: Decision Tree and Random Forest.
- Evaluation: 80/20 stratified train/test split (723 held-out samples).
- Result on this dataset: **100% held-out accuracy for both models**, with a
  perfect confusion matrix. That is believable here because the classes were
  collected under controlled conditions and are far apart in feature space —
  it does **not** mean the system would be perfect in an uncontrolled
  environment. Sensor drift, humidity, cross-sensitivity and mixed gases
  would all reduce real-world accuracy (see Roadmap).
- The dashboard serves the Random Forest (100 trees) and shows prediction
  confidence from `predict_proba`.

## Run it

```bash
pip install -r requirements.txt
```

### With hardware (live mode)

1. Flash `firmware/esp32_gas_identifier.ino` to the ESP32 (Arduino IDE,
   ESP32 board package). See [`firmware/README.md`](firmware/README.md).
2. Pair the ESP32 over Bluetooth and note its COM port.
3. Start the dashboard:

   ```bash
   # Windows (PowerShell)
   $env:SERIAL_PORT="COM7"; python app/main.py

   # Linux/macOS
   SERIAL_PORT=/dev/ttyUSB0 python app/main.py
   ```

4. Open http://localhost:5000

Live readings are also appended to the dataset, so the model keeps improving
as more data is collected.

### Without hardware (demo mode)

If no serial port is available — or `DEMO_MODE=1` is set — the app runs in
**demo mode**: simulated readings sampled around the real per-class averages
from the dataset, clearly labelled `DEMO` in the UI and API (`"demo": true`).
This makes the dashboard hostable for online demos:

```bash
DEMO_MODE=1 python app/main.py
```

### Tools

```bash
python tools/serial_monitor.py   # verify ESP32 serial output
python tools/collect_data.py     # collect labelled dataset rows
python tools/train_model.py      # train + evaluate Decision Tree & Random Forest
```

### Hosting the dashboard

The Flask app is hostable as-is (e.g. Render/Railway free tier, `Dockerfile`
included) in demo mode: the host's `PORT` environment variable is honoured
automatically. A hosted instance cannot reach the physical ESP32, so it will
always run in demo mode — live mode is for running locally next to the
hardware. (Next step for true remote live data: have the ESP32 publish over
Wi-Fi/MQTT to a cloud broker instead of Bluetooth.)

### API

| Endpoint | Description |
|----------|-------------|
| `GET /` | Live dashboard |
| `GET /api/data` | Latest reading, prediction, confidence, alert, mode |
| `GET /api/history` | Last 100 readings for charts |
| `GET /api/stats` | Dataset statistics and model test accuracy |

## Project structure

```
├── app/
│   └── main.py                        # Flask dashboard + ML prediction (live/demo)
├── firmware/
│   ├── esp32_gas_identifier.ino       # ESP32 sketch: sensor read + BT serial stream
│   └── README.md                      # Wiring, pins, flashing notes
├── tools/
│   ├── collect_data.py                # Bluetooth serial → dataset CSV
│   ├── train_model.py                 # Decision Tree vs Random Forest evaluation
│   └── serial_monitor.py              # Raw serial output checker
├── data/
│   └── gas_dataset.csv                # 3,612 labelled sensor samples
├── Dockerfile                         # Container deploy (demo mode)
├── requirements.txt
└── README.md
```

## Interview talking points

- **What is sensor fingerprinting?** No single MQ sensor identifies a gas —
  each is cross-sensitive. The *pattern* across MQ2/MQ3/MQ135 is distinct per
  gas (LPG→MQ2 spike, alcohol→MQ3, CO2→MQ135); the classifier learns that
  fingerprint. This is the same principle as a biological nose / E-Nose.
- **Why Random Forest over a single Decision Tree?** Bagging many trees
  reduces variance and gives confidence via vote share; both models were
  compared on a held-out split before choosing.
- **Why is accuracy 100%, and is that suspicious?** Controlled collection +
  well-separated classes. Honest answer: expect degradation with drift,
  humidity and mixed gases; mitigation is more diverse data, recalibration,
  and per-class metrics instead of headline accuracy.
- **Class imbalance:** 82% NORMAL. Handled with stratified splitting and
  per-class precision/recall; next step is collecting more LPG/CO2 samples.
- **Where does ML run — ESP32 or Python?** In this repo, Python. The report's
  TinyML design (quantised model on the ESP32 for standalone alerts) is the
  roadmap; the firmware currently does threshold-based preliminary labelling
  only, and the trained model does final classification.
- **Bluetooth vs Wi-Fi:** Bluetooth serial is simple and reliable locally;
  Wi-Fi + MQTT would enable cloud hosting of *live* data and mobile alerts.
- **Safety note:** MQ sensors are indicative, not certified gas detectors —
  this is a monitoring/learning system, not a life-safety device.

## Roadmap

- [ ] TinyML on-device inference on the ESP32 (quantised model, standalone alerts)
- [ ] Add methane / CO / smoke classes with labelled data collection
- [ ] Collect a larger, balanced dataset across days/conditions
- [ ] Wi-Fi + MQTT publishing from ESP32 for true remote live dashboard + mobile alerts
- [ ] Buzzer/LED alert output on the ESP32 for HIGH readings
- [ ] Sensor calibration (Ro/Rs ratio, ppm conversion) instead of raw ADC
- [ ] Model persistence (joblib) + versioning instead of retraining at startup
- [ ] Wiring diagram and setup photos
