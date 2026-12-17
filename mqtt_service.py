import json
import logging
import threading
import uuid
from datetime import datetime
from typing import Any, Dict, Tuple

import paho.mqtt.client as mqtt

import config
import db

logger = logging.getLogger("landslide.mqtt")


class MQTTService:
    """Mengelola koneksi MQTT ke broker.emqx.io untuk subscribe sensor & publish kontrol."""

    def __init__(self) -> None:
        client_id = f"flask-landslide-ews-{uuid.uuid4().hex[:8]}"
        self.client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=client_id,
        )
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        self.client.reconnect_delay_set(min_delay=2, max_delay=30)

        self._lock = threading.Lock()
        self._started = False
        self._connected = False
        self._last_error: str = ""
        self._last_message_at: str = ""
        self._messages_received: int = 0

    def start(self) -> None:
        """Memulai koneksi MQTT di background thread tanpa memblokir Flask."""
        with self._lock:
            if self._started:
                return
            self._started = True

        try:
            self.client.connect_async(
                config.MQTT_BROKER,
                config.MQTT_PORT,
                keepalive=config.MQTT_KEEPALIVE,
            )
            self.client.loop_start()
            logger.info(
                "MQTT service dimulai -> %s:%s",
                config.MQTT_BROKER,
                config.MQTT_PORT,
            )
        except Exception as exc:
            with self._lock:
                self._last_error = str(exc)
            logger.exception("Gagal memulai MQTT service: %s", exc)

    def stop(self) -> None:
        """Menghentikan loop MQTT secara bersih."""
        try:
            self.client.loop_stop()
            self.client.disconnect()
        except Exception:
            pass

    def _on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        if reason_code == 0:
            with self._lock:
                self._connected = True
                self._last_error = ""
            client.subscribe(config.MQTT_TOPIC_SENSOR, qos=1)
            logger.info("Terhubung ke MQTT broker & subscribe %s", config.MQTT_TOPIC_SENSOR)
        else:
            with self._lock:
                self._connected = False
                self._last_error = f"Connect failed: {reason_code}"
            logger.warning("Gagal terhubung ke MQTT broker: %s", reason_code)

    def _on_disconnect(self, client, userdata, flags, reason_code, properties) -> None:
        with self._lock:
            self._connected = False
        if reason_code != 0:
            logger.warning("Koneksi MQTT terputus (code=%s), mencoba reconnect...", reason_code)

    def _on_message(self, client, userdata, msg) -> None:
        raw_payload = msg.payload.decode("utf-8", errors="replace").strip()
        try:
            data = json.loads(raw_payload)
            if not isinstance(data, dict):
                raise ValueError("Payload JSON harus berupa object")

            required_fields = (
                "soil_raw",
                "moisture",
                "delta_tilt",
                "delta_pitch",
                "delta_roll",
                "temperature",
                "pressure",
                "status",
            )
            missing = [f for f in required_fields if f not in data]
            if missing:
                logger.warning("Payload kurang field %s: %s", missing, raw_payload)

            db.insert_sensor_reading(data)

            with self._lock:
                self._messages_received += 1
                self._last_message_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        except Exception as exc:
            with self._lock:
                self._last_error = f"Parse error: {exc}"
            logger.warning("Gagal memproses pesan MQTT (%s): %s", exc, raw_payload)

    def publish_control(
        self, command: str, value: Any = None, source: str = "dashboard"
    ) -> Tuple[bool, str]:
        """Mengirim perintah kontrol ke ESP32 melalui topic iot/longsor/control."""
        payload_obj: Dict[str, Any] = {
            "command": command,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        if value is not None:
            payload_obj["value"] = value

        payload_str = json.dumps(payload_obj)
        db.insert_control_log(command=command, payload=payload_str, source=source)

        with self._lock:
            is_connected = self._connected

        if not is_connected:
            return False, "MQTT broker belum terhubung, perintah dicatat di log lokal."

        info = self.client.publish(config.MQTT_TOPIC_CONTROL, payload_str, qos=1)
        if info.rc == mqtt.MQTT_ERR_SUCCESS:
            logger.info("Publish kontrol ke %s: %s", config.MQTT_TOPIC_CONTROL, payload_str)
            return True, "Perintah berhasil dikirim ke ESP32."
        return False, f"Gagal publish MQTT (rc={info.rc})."

    def get_status(self) -> Dict[str, Any]:
        """Mengembalikan status koneksi MQTT saat ini."""
        with self._lock:
            return {
                "connected": self._connected,
                "broker": config.MQTT_BROKER,
                "port": config.MQTT_PORT,
                "topic_sensor": config.MQTT_TOPIC_SENSOR,
                "topic_control": config.MQTT_TOPIC_CONTROL,
                "last_error": self._last_error,
                "last_message_at": self._last_message_at,
                "messages_received": self._messages_received,
            }


mqtt_service = MQTTService()

