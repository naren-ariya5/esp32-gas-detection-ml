# ESP32 Gas Detection with Machine Learning

An embedded + ML system that detects and classifies gases using an **ESP32**
with **MQ2, MQ3 and MQ135** gas sensors. Sensor readings stream to a Python
application over Bluetooth serial, where a **Random Forest** classifier
identifies the gas type (NORMAL / LPG / CO2 / ALCOHOL) and a **Flask
dashboard** shows live values, predictions, confidence and alerts.

![Python](https://img.shields.io/badge/Python-3.10+-blue)
![Flask](https://img.shields.io/badge/Flask-dashboard-black)
![scikit-learn](https://img.shields.io/badge/scikit--learn-RandomForest-orange)
![ESP32](https://img.shields.io/badge/ESP32-MQ2%20%7C%20MQ3%20%7C%20MQ135-green)

## How it works

```
 MQ2 ──┐
 MQ3 ──┼──► ESP32 (ADC read) ──► Bluetooth serial ──► Python app
 MQ135─┘        "MQ2:905, MQ3:715, MQ135:221 => NORMAL"      │
                                                              ▼
                                          Random Forest classifier
                                          (trained on 3,612 samples)
                                                              │
                                                              ▼
                                          Flask dashboard + JSON API
                                          live values · prediction ·
                                          confidence · alerts · charts
```

1. The ESP32 reads the three MQ sensors (12-bit ADC, 0–4095).
2. It streams one labelled line per reading over Bluetooth serial.
3. `tools/collect_data.py` records those lines into the dataset.
4. `tools/train_model.py` trains/evaluates the classifiers.
5. `app/main.py` serves the dashboard, predicting the gas type in real time
   and raising threshold alerts.

## Hardware

| Component | Purpose |
|-----------|---------|
| ESP32 | Reads sensors, streams data over Bluetooth serial |
| MQ2 | Combustible gas / LPG / smoke detection |
| MQ3 | Alcohol vapour detection |
| MQ135 | Air quality / CO2 / NH3 detection |

Wiring details and the firmware sketch are tracked in
[`firmware/README.md`](firmware/README.md) (sketch + wiring photos to be added).

## Dataset

`data/gas_dataset.csv` — **3,612 labelled samples** collected from the real
sensors, with raw ADC values for MQ2/MQ3/MQ135:

| Label | Samples | Avg MQ2 | Avg MQ3 | Avg MQ135 |
|-------|--------:|--------:|--------:|----------:|
| NORMAL | 2,951 | 949 | 1,425 | 327 |
| ALCOHOL | 367 | 1,189 | 3,735 | 997 |
| CO2 | 162 | 1,146 | 1,665 | 3,644 |
| LPG | 132 | 3,645 | 1,745 | 450 |

Each gas produces a distinct sensor signature (e.g. LPG spikes MQ2, alcohol
spikes MQ3, CO2 spikes MQ135), which is what makes classification work well.
The dataset is imbalanced (mostly NORMAL), so evaluation uses a stratified
split and per-class metrics, not accuracy alone.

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

1. Pair the ESP32 over Bluetooth and note its COM port.
2. Start the dashboard:

   ```bash
   # Windows (PowerShell)
   $env:SERIAL_PORT="COM7"; python app/main.py

   # Linux/macOS
   SERIAL_PORT=/dev/ttyUSB0 python app/main.py
   ```

3. Open http://localhost:5000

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

The Flask app is hostable as-is (e.g. Render/Railway free tier) in demo mode:
set the start command to `python app/main.py`; the host's `PORT` environment
variable is honoured automatically. A hosted instance cannot reach the
physical ESP32, so it will always run in demo mode — live mode is for running
locally next to the hardware. (Next step for true remote live data: have the
ESP32 publish over Wi-Fi/MQTT to a cloud broker instead of Bluetooth.)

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
│   └── main.py              # Flask dashboard + ML prediction (live/demo)
├── tools/
│   ├── collect_data.py      # Bluetooth serial → dataset CSV
│   ├── train_model.py       # Decision Tree vs Random Forest evaluation
│   └── serial_monitor.py    # Raw serial output checker
├── data/
│   └── gas_dataset.csv      # 3,612 labelled sensor samples
├── firmware/
│   └── README.md            # ESP32 sketch + wiring (to be added)
├── requirements.txt
└── README.md
```

## Team & My Role

**Naren Ariya** — Developer. Designed and built the system end to end:
sensor interfacing with the ESP32, Bluetooth serial data pipeline, labelled
dataset collection, ML model training/evaluation, and the Flask real-time
dashboard.

## Interview talking points

- **Why three sensors?** Each MQ sensor is cross-sensitive; no single sensor
  identifies a gas. The *pattern* across MQ2/MQ3/MQ135 separates the classes —
  that is exactly what the classifier learns.
- **Why Random Forest over a single Decision Tree?** Bagging many trees
  reduces variance and gives calibrated-ish confidence via vote share; both
  models were compared on a held-out split before choosing.
- **Why is accuracy 100%, and is that suspicious?** Controlled collection +
  well-separated classes. Honest answer: expect degradation with drift,
  humidity and mixed gases; mitigation is more diverse data, recalibration,
  and per-class metrics instead of headline accuracy.
- **Class imbalance:** 82% NORMAL. Handled with stratified splitting and
  per-class precision/recall; next step is collecting more LPG/CO2 samples.
- **Bluetooth vs Wi-Fi:** Bluetooth serial is simple and reliable locally;
  Wi-Fi + MQTT would enable cloud hosting of *live* data and alerts.
- **Safety note:** MQ sensors are indicative, not certified gas detectors —
  this is a monitoring/learning system, not a life-safety device.

## Roadmap

- [ ] Add ESP32 firmware sketch, wiring diagram and setup photos
- [ ] Collect a larger, balanced dataset across days/conditions
- [ ] Wi-Fi + MQTT publishing from ESP32 for true remote live dashboard
- [ ] Buzzer/LED alert output on the ESP32 for HIGH readings
- [ ] Sensor calibration (Ro/Rs ratio, ppm conversion) instead of raw ADC
- [ ] Model persistence (joblib) + versioning instead of retraining at startup
