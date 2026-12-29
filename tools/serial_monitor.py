"""
Simple serial monitor: prints everything the ESP32 sends over USB/Bluetooth
serial. Useful to verify wiring and the line format before collecting data.

Usage:
    python tools/serial_monitor.py
    SERIAL_PORT=COM5 SERIAL_BAUD=115200 python tools/serial_monitor.py
"""

import os
import platform
import time

import serial

PORT = os.environ.get(
    "SERIAL_PORT", "COM5" if platform.system() == "Windows" else "/dev/ttyUSB0"
)
BAUD = int(os.environ.get("SERIAL_BAUD", "115200"))


def main():
    try:
        device = serial.Serial(PORT, BAUD, timeout=1)
        time.sleep(2)  # let the board reset after opening the port
        print(f"Connected to {PORT} @ {BAUD}. Press Ctrl+C to stop.\n")
        while True:
            data = device.readline().decode("utf-8", errors="ignore").strip()
            if data:
                print("Received:", data)
    except serial.SerialException:
        print(f"Error: could not open {PORT}. Check the COM port / connection.")
    except KeyboardInterrupt:
        print("\nStopped by user")


if __name__ == "__main__":
    main()
