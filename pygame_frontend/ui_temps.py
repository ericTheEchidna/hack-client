"""Background temperature poller using lm-sensors (sensors -j) and nvidia-smi."""

import json
import subprocess
import threading
import time


_POLL_INTERVAL = 5.0   # seconds between sensor reads

# Sensors to extract via lm-sensors: (label, chip_substring, sensor_key, field_key)
_WANTED = [
    ("CPU", "k10temp",       "Tctl",      "temp1_input"),
    ("NVM", "nvme-pci-0100", "Composite", "temp1_input"),
]


def _temp_color(c):
    """Return an RGB tuple for a temperature in Celsius."""
    if c < 50:
        return (100, 210, 100)   # green
    if c < 70:
        return (230, 200,  60)   # yellow
    if c < 80:
        return (230, 130,  40)   # orange
    return (230,  60,  60)       # red


class TempMonitor:
    """Polls lm-sensors and nvidia-smi in the background; thread-safe reads via .readings."""

    def __init__(self):
        self._lock = threading.Lock()
        self._readings = []   # list of (label, temp_c)
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    @property
    def readings(self):
        with self._lock:
            return list(self._readings)

    def _poll_sensors(self):
        try:
            out = subprocess.check_output(
                ["sensors", "-j"], stderr=subprocess.DEVNULL, timeout=3
            )
            data = json.loads(out)
        except Exception:
            return []

        results = []
        for label, chip_sub, sensor_key, field_key in _WANTED:
            for chip, sensors in data.items():
                if chip_sub in chip and sensor_key in sensors:
                    val = sensors[sensor_key].get(field_key)
                    if val is not None:
                        results.append((label, float(val)))
                        break
        return results

    def _poll_gpu(self):
        try:
            out = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=temperature.gpu",
                 "--format=csv,noheader,nounits"],
                stderr=subprocess.DEVNULL, timeout=3,
            )
            temps = [float(t.strip()) for t in out.decode().splitlines() if t.strip()]
            return [("GPU", temps[0])] if temps else []
        except Exception:
            return []

    def _run(self):
        while True:
            readings = self._poll_sensors() + self._poll_gpu()
            with self._lock:
                self._readings = readings
            time.sleep(_POLL_INTERVAL)
