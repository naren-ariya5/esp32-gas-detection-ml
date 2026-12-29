"""
Dataset collector: reads labelled gas-sensor lines from the ESP32 over
Bluetooth serial and appends them to data/gas_dataset.csv.

Expected line format from the ESP32:
    MQ2:905, MQ3:715, MQ135:221 => NORMAL

Usage:
    python tools/collect_data.py
    SERIAL_PORT=COM3 SERIAL_BAUD=9600 python tools/collect_data.py
"""

import csv
import os
import platform

import serial

PORT = os.environ.get(
    "SERIAL_PORT", "COM3" if platform.system() == "Windows" else "/dev/ttyUSB0"
)
BAUD = int(os.environ.get("SERIAL_BAUD", "9600"))
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FILE_NAME = os.environ.get(
    "GAS_DATASET", os.path.join(BASE_DIR, "..", "data", "gas_dataset.csv")
)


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


def main():
    if not os.path.exists(FILE_NAME):
        with open(FILE_NAME, "w", newline="") as f:
            csv.writer(f).writerow(["MQ2", "MQ3", "MQ135", "Label"])

    ser = serial.Serial(PORT, BAUD, timeout=1)
    print(f"Receiving Bluetooth data on {PORT} @ {BAUD}, saving to {FILE_NAME}")
    print("Press Ctrl+C to stop.\n")
    try:
        while True:
            if ser.in_waiting:
                line = ser.readline().decode("utf-8", errors="ignore").strip()
                result = parse_data(line)
                if result:
                    print(f"Saved: {result[0]}, {result[1]}, {result[2]}, {result[3]}")
                    with open(FILE_NAME, "a", newline="") as f:
                        csv.writer(f).writerow(result)
    except KeyboardInterrupt:
        print("\nStopped by user")


if __name__ == "__main__":
    main()
