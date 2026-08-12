import json
import logging

import paho.mqtt.client as mqtt
from pydantic import ValidationError

from .db import Database
from .schemas import MeasurementIn

logger = logging.getLogger(__name__)


class MQTTService:
    def __init__(self, db: Database, host: str, port: int, username: str,
                 password: str, topic: str):
        self.db = db
        self.host = host
        self.port = port
        self.topic = topic
        self.client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id="power-platform-api",
        )
        self.client.username_pw_set(username, password)
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            client.subscribe(self.topic, qos=1)
            logger.info("Subscribed to MQTT topic %s", self.topic)
        else:
            logger.error("MQTT connection failed: %s", reason_code)

    def _on_message(self, client, userdata, message):
        try:
            payload = json.loads(message.payload.decode("utf-8"))
            topic_parts = message.topic.split("/")
            payload.setdefault("device_id", topic_parts[1])
            item = MeasurementIn.model_validate(payload)
            self.db.insert(item)
        except (UnicodeDecodeError, json.JSONDecodeError, ValidationError, IndexError) as exc:
            logger.warning("Rejected MQTT message on %s: %s", message.topic, exc)
        except Exception:
            logger.exception("Failed to store MQTT message")

    def start(self) -> None:
        self.client.connect_async(self.host, self.port, keepalive=60)
        self.client.loop_start()

    def stop(self) -> None:
        self.client.disconnect()
        self.client.loop_stop()

