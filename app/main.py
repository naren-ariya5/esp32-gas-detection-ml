"""
ESP32 Gas Detection + ML Dashboard
==================================

Reads MQ2 / MQ3 / MQ135 gas-sensor values streamed from an ESP32 over
Bluetooth serial, classifies the gas type with a Random Forest model trained
on data/gas_dataset.csv, and serves a live Flask dashboard.

Modes
-----
LIVE mode : a serial port is available (real ESP32 hardware connected).
DEMO mode : no serial port / no hardware. The dashboard runs with simulated
            sensor readings (sampled around the real per-class averages from
            the dataset) so it can be hosted online for demos/interviews.
            Demo readings are clearly labelled "DEMO" in the UI and API.

Configuration (environment variables)
-------------------------------------
SERIAL_PORT   Serial/Bluetooth COM port      (default: COM7 on Windows,
                                               /dev/ttyUSB0 on Linux/macOS)
SERIAL_BAUD   Baud rate                      (default: 115200)
DEMO_MODE     "1" forces demo mode, "0" forces live mode
              (default: auto — demo if the serial port cannot be opened)
GAS_DATASET   Path to the CSV dataset        (default: ../data/gas_dataset.csv)
PORT          Web server port                (default: 5000; hosts like
                                               Render set this automatically)
"""

import csv
import os
import platform
import random
import threading
import time
import warnings
from collections import deque
from datetime import datetime

import pandas as pd
from flask import Flask, jsonify, render_template_string
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

try:
    import serial  # pyserial; optional so the app can run hosted in demo mode
except ImportError:  # pragma: no cover
    serial = None

warnings.filterwarnings("ignore")

# ================= CONFIG =================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PORT = "COM7" if platform.system() == "Windows" else "/dev/ttyUSB0"
SERIAL_PORT = os.environ.get("SERIAL_PORT", DEFAULT_PORT)
SERIAL_BAUD = int(os.environ.get("SERIAL_BAUD", "115200"))
DATASET_PATH = os.environ.get(
    "GAS_DATASET", os.path.join(BASE_DIR, "..", "data", "gas_dataset.csv")
)
MAX_HISTORY = 100

# ================= GLOBAL STATE =================
lock = threading.Lock()
latest_data = {
    "mq2": 0, "mq3": 0, "mq135": 0,
    "label": "UNKNOWN", "prediction": "WAIT", "confidence": 0,
    "alert": "NORMAL", "alert_level": "NORMAL", "accuracy": 0,
    "timestamp": "--:--:--", "data_count": 0,
    "mode": "demo", "demo": True,
}
history = {
    "timestamps": deque(maxlen=MAX_HISTORY),
    "mq2": deque(maxlen=MAX_HISTORY),
    "mq3": deque(maxlen=MAX_HISTORY),
    "mq135": deque(maxlen=MAX_HISTORY),
    "predictions": deque(maxlen=MAX_HISTORY),
}

THRESHOLDS = {"MEDIUM": 2000, "HIGH": 4000}  # raw ADC counts (0-4095)

model = None
model_accuracy = 0.0
class_profiles = {}  # label -> (mean MQ2, mean MQ3, mean MQ135), for demo mode


# ================= DATA / MODEL =================
def load_dataset():
    df = pd.read_csv(DATASET_PATH, on_bad_lines="skip")
    df.columns = [c.strip() for c in df.columns]
    df["Label"] = df["Label"].astype(str).str.strip().str.upper()
    return df.dropna()


def train_model():
    """Train Random Forest; report honest held-out (test split) accuracy."""
    global model, model_accuracy, class_profiles
    try:
        df = load_dataset()
        X, y = df[["MQ2", "MQ3", "MQ135"]], df["Label"]
        class_profiles = {
            label: tuple(group[["MQ2", "MQ3", "MQ135"]].mean())
            for label, group in df.groupby("Label")
        }
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y
        )
        clf = RandomForestClassifier(n_estimators=100, random_state=42)
        clf.fit(X_train, y_train)
        model_accuracy = clf.score(X_test, y_test)
        clf.fit(X, y)  # refit on all data for serving
        model = clf
        print(f"Model trained on {len(df)} samples, "
              f"held-out test accuracy: {model_accuracy:.2%}")
    except Exception as exc:
        print(f"Training error: {exc}")


def predict(mq2, mq3, mq135):
    if model is None:
        return "TRAINING...", 0.0
    frame = pd.DataFrame([[mq2, mq3, mq135]], columns=["MQ2", "MQ3", "MQ135"])
    prediction = model.predict(frame)[0]
    confidence = float(max(model.predict_proba(frame)[0]) * 100)
    return prediction, confidence


def check_alerts(mq2, mq3, mq135):
    alerts, level = [], "NORMAL"
    for name, value in (("MQ2", mq2), ("MQ3", mq3), ("MQ135", mq135)):
        if value >= THRESHOLDS["HIGH"]:
            alerts.append(f"HIGH {name}")
            level = "HIGH"
        elif value >= THRESHOLDS["MEDIUM"]:
            alerts.append(f"MEDIUM {name}")
            if level != "HIGH":
                level = "MEDIUM"
    if alerts:
        return "⚠️ " + " | ".join(alerts), level
    return "✅ NORMAL", "NORMAL"


def parse_data(line):
    """Parse: MQ2:905, MQ3:715, MQ135:221 => NORMAL"""
    try:
        data_part, label = line.split("=>")
        parts = data_part.split(",")
        mq2 = int(parts[0].split(":")[1])
        mq3 = int(parts[1].split(":")[1])
        mq135 = int(parts[2].split(":")[1])
        return mq2, mq3, mq135, label.strip().upper()
    except Exception:
        return None


def publish_reading(mq2, mq3, mq135, label, mode, counter):
    prediction, confidence = predict(mq2, mq3, mq135)
    alert_status, alert_level = check_alerts(mq2, mq3, mq135)
    timestamp = datetime.now().strftime("%H:%M:%S")
    with lock:
        history["timestamps"].append(timestamp)
        history["mq2"].append(mq2)
        history["mq3"].append(mq3)
        history["mq135"].append(mq135)
        history["predictions"].append(prediction)
        latest_data.update({
            "mq2": mq2, "mq3": mq3, "mq135": mq135,
            "label": label, "prediction": prediction,
            "confidence": round(confidence, 1),
            "alert": alert_status, "alert_level": alert_level,
            "accuracy": round(model_accuracy * 100, 1),
            "timestamp": timestamp, "data_count": counter,
            "mode": mode, "demo": mode == "demo",
        })
    print(f"[{mode}] MQ2={mq2} MQ3={mq3} MQ135={mq135} "
          f"label={label} prediction={prediction}")


# ================= LIVE SERIAL LOOP =================
def serial_loop(ser):
    counter = 0
    while True:
        try:
            if ser.in_waiting:
                line = ser.readline().decode("utf-8", errors="ignore").strip()
                result = parse_data(line)
                if result:
                    counter += 1
                    mq2, mq3, mq135, label = result
                    # Keep growing the dataset from real hardware readings.
                    try:
                        with open(DATASET_PATH, "a", newline="") as f:
                            csv.writer(f).writerow([mq2, mq3, mq135, label])
                    except OSError as exc:
                        print(f"Dataset append skipped: {exc}")
                    publish_reading(mq2, mq3, mq135, label, "live", counter)
        except Exception as exc:
            print(f"Serial loop error: {exc}")
            time.sleep(0.5)


# ================= DEMO LOOP =================
def demo_loop():
    """Simulate readings around the real per-class dataset averages.

    Mostly NORMAL, with occasional LPG / CO2 / ALCOHOL episodes so the
    dashboard, alerts and ML prediction can be demonstrated without
    hardware. Every reading is labelled demo in the UI/API.
    """
    rng = random.Random()
    counter = 0
    current = "NORMAL"
    ticks_left = 0
    while True:
        if ticks_left <= 0:
            current = rng.choices(
                ["NORMAL", "LPG", "CO2", "ALCOHOL"],
                weights=[70, 10, 10, 10],
            )[0]
            ticks_left = rng.randint(4, 10)
        ticks_left -= 1
        counter += 1
        means = class_profiles.get(current, (950, 1400, 330))
        values = [
            max(0, min(4095, int(rng.gauss(mean, max(40, mean * 0.08)))))
            for mean in means
        ]
        publish_reading(values[0], values[1], values[2], current,
                        "demo", counter)
        time.sleep(2)


def start_data_source():
    """Decide live vs demo and start the matching background thread."""
    forced = os.environ.get("DEMO_MODE", "").strip()
    if forced != "1" and serial is not None:
        try:
            ser = serial.Serial(SERIAL_PORT, SERIAL_BAUD, timeout=1)
            time.sleep(2)
            print(f"Connected to serial port {SERIAL_PORT} — LIVE mode")
            threading.Thread(target=serial_loop, args=(ser,),
                             daemon=True).start()
            return "live"
        except Exception as exc:
            print(f"Serial unavailable ({exc}) — falling back to DEMO mode")
            if forced == "0":
                raise
    else:
        print("DEMO mode (simulated readings, no hardware)")
    threading.Thread(target=demo_loop, daemon=True).start()
    return "demo"


# ================= FLASK WEB =================
app = Flask(__name__)

HTML_PAGE = """
<!DOCTYPE html>
<html>
<head>
    <title>Gas Monitoring Dashboard — ESP32 + ML</title>
    <meta http-equiv="refresh" content="2">
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <style>
        * { margin:0; padding:0; box-sizing:border-box; }
        body { font-family:'Segoe UI',Tahoma,sans-serif;
               background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);
               color:#fff; padding:20px; }
        .container { max-width:1400px; margin:0 auto; }
        h1 { text-align:center; margin-bottom:10px; font-size:2.4em; }
        .stats-badge { text-align:center; margin-bottom:20px; opacity:.95; }
        .demo-banner { background:#ff9800; color:#212121; font-weight:bold;
                       text-align:center; padding:10px; border-radius:10px;
                       margin-bottom:20px; }
        .grid { display:grid; gap:20px; margin-bottom:20px;
                grid-template-columns:repeat(auto-fit,minmax(300px,1fr)); }
        .card { background:rgba(255,255,255,.95); padding:20px;
                border-radius:15px; color:#333;
                box-shadow:0 8px 32px rgba(0,0,0,.1); }
        .card h2 { color:#667eea; margin-bottom:15px; font-size:1.25em; }
        .value { font-size:2.4em; font-weight:bold; color:#764ba2; }
        .unit { font-size:.8em; color:#999; }
        .stats { display:inline-block; margin:6px 6px 0 0; font-size:.8em;
                 background:rgba(0,0,0,.08); padding:5px 10px;
                 border-radius:10px; }
        .chart-container { background:rgba(255,255,255,.95); padding:20px;
                           border-radius:15px; margin-bottom:20px; }
        .chart-container h2 { color:#333; margin-bottom:15px; }
    </style>
</head>
<body>
<div class="container">
    <h1>🔥 Gas Monitoring Dashboard 🔥</h1>
    <div class="stats-badge">
        ESP32 + MQ2/MQ3/MQ135 + Random Forest ML |
        Readings: {{data_count}} | Last update: {{timestamp}}
    </div>
    {% if demo %}
    <div class="demo-banner">
        DEMO MODE — simulated sensor readings (no hardware connected).
        Connect the ESP32 over Bluetooth serial for live data.
    </div>
    {% endif %}
    <div class="grid">
        <div class="card"><h2>🔵 MQ2 (Combustible gas / LPG)</h2>
            <div class="value">{{mq2}} <span class="unit">ADC</span></div></div>
        <div class="card"><h2>🟢 MQ3 (Alcohol)</h2>
            <div class="value">{{mq3}} <span class="unit">ADC</span></div></div>
        <div class="card"><h2>🟡 MQ135 (Air quality / CO2)</h2>
            <div class="value">{{mq135}} <span class="unit">ADC</span></div></div>
    </div>
    <div class="grid">
        <div class="card"><h2>🎯 Actual label</h2>
            <div class="value">{{label}}</div>
            <span class="stats">{{ 'Simulated scenario' if demo else 'From sensor stream' }}</span></div>
        <div class="card"><h2>🤖 ML prediction</h2>
            <div class="value">{{prediction}}</div>
            <span class="stats">Confidence: {{confidence}}%</span>
            <span class="stats">Test accuracy: {{accuracy}}%</span></div>
        <div class="card"><h2>⚠️ Alert status</h2>
            <div class="value">{{alert}}</div>
            <span class="stats">Mode: {{mode|upper}}</span></div>
    </div>
    <div class="chart-container">
        <h2>📊 Real-time sensor readings</h2>
        <div id="liveChart"></div>
    </div>
</div>
<script>
function updateChart() {
    fetch('/api/history').then(r => r.json()).then(data => {
        if (!data.timestamps.length) return;
        const traces = [
            ['MQ2', data.mq2, '#ff6b6b'],
            ['MQ3', data.mq3, '#4ecdc4'],
            ['MQ135', data.mq135, '#f7b731'],
        ].map(([name, y, color]) => ({
            x: data.timestamps, y: y, name: name, type: 'scatter',
            mode: 'lines+markers', line: {color: color, width: 2},
            marker: {size: 6}
        }));
        Plotly.newPlot('liveChart', traces, {
            xaxis: {title: 'Time'}, yaxis: {title: 'ADC value (0-4095)'},
            paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)',
            font: {color: '#333'}
        }, {responsive: true});
    }).catch(e => console.error(e));
}
setInterval(updateChart, 2000);
updateChart();
</script>
</body>
</html>
"""


@app.route("/")
def dashboard():
    with lock:
        data = dict(latest_data)
    return render_template_string(HTML_PAGE, **data)


@app.route("/api/data")
def api_data():
    with lock:
        return jsonify(dict(latest_data))


@app.route("/api/history")
def api_history():
    with lock:
        return jsonify({
            "timestamps": list(history["timestamps"]),
            "mq2": list(history["mq2"]),
            "mq3": list(history["mq3"]),
            "mq135": list(history["mq135"]),
            "predictions": list(history["predictions"]),
            "mode": latest_data["mode"],
            "demo": latest_data["demo"],
        })


@app.route("/api/stats")
def api_stats():
    try:
        df = load_dataset()
        return jsonify({
            "total_readings": int(len(df)),
            "label_counts": df["Label"].value_counts().to_dict(),
            "avg_mq2": round(float(df["MQ2"].mean()), 2),
            "avg_mq3": round(float(df["MQ3"].mean()), 2),
            "avg_mq135": round(float(df["MQ135"].mean()), 2),
            "model_test_accuracy_percent": round(model_accuracy * 100, 2),
            "mode": latest_data["mode"],
            "demo": latest_data["demo"],
        })
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


train_model()
start_data_source()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    print(f"Dashboard: http://localhost:{port}  API: /api/data")
    app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)
