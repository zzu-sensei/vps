#!/usr/bin/env python3
import argparse
import json
import math
import os
import random
import time
from datetime import datetime, timedelta, timezone

import paho.mqtt.client as mqtt


def measurement(device_id: str, timestamp: datetime, index: int) -> dict:
    hour = timestamp.hour + timestamp.minute / 60
    morning = 500 * math.exp(-((hour - 9) / 2.4) ** 2)
    evening = 850 * math.exp(-((hour - 19) / 3.0) ** 2)
    power = max(40, 320 + morning + evening + random.gauss(0, 35))
    voltage = 220 + random.gauss(0, 1.8)
    power_factor = min(0.99, max(0.75, 0.9 + random.gauss(0, 0.025)))
    current = power / max(voltage * power_factor, 1)
    return {
        "device_id": device_id,
        "timestamp": timestamp.isoformat(),
        "voltage": round(voltage, 2),
        "current": round(current, 3),
        "active_power": round(power, 2),
        "power_factor": round(power_factor, 3),
        "frequency": round(50 + random.gauss(0, 0.025), 3),
        "energy_kwh": round(index * power / 60_000, 5),
        "temperature": round(25 + power / 500 + random.gauss(0, 0.2), 2),
        "metadata": {"source": "simulator", "firmware": "demo-1.0"},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Publish realistic power telemetry")
    parser.add_argument("--continuous", action="store_true")
    parser.add_argument("--history-hours", type=int, default=72)
    parser.add_argument("--history-step-minutes", type=int, default=15)
    args = parser.parse_args()
    host = os.getenv("MQTT_HOST", "localhost")
    port = int(os.getenv("MQTT_PORT", "1883"))
    username = os.getenv("MQTT_USERNAME", "stm32")
    password = os.getenv("MQTT_PASSWORD", "")
    device_id = os.getenv("DEVICE_ID", "stm32-demo-01")
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"sim-{device_id}")
    client.username_pw_set(username, password)
    client.connect(host, port, 60)
    client.loop_start()
    topic = f"power/{device_id}/telemetry"
    step = timedelta(minutes=args.history_step_minutes)
    timestamp = datetime.now(timezone.utc) - timedelta(hours=args.history_hours)
    index = 0
    while timestamp <= datetime.now(timezone.utc):
        info = client.publish(topic, json.dumps(measurement(device_id, timestamp, index)), qos=1)
        info.wait_for_publish()
        timestamp += step
        index += 1
    while args.continuous:
        payload = measurement(device_id, datetime.now(timezone.utc), index)
        client.publish(topic, json.dumps(payload), qos=1).wait_for_publish()
        index += 1
        time.sleep(10)
    client.disconnect()
    client.loop_stop()


if __name__ == "__main__":
    main()

