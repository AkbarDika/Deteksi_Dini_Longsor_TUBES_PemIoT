"""Simulator ESP32 untuk menguji pipeline MQTT Landslide Early Warning System."""

import json
import random
import time
import uuid

import paho.mqtt.client as mqtt

import config


def determine_status(moisture: float, delta_tilt: float) -> str:
    if delta_tilt >= 5.0 or (delta_tilt >= 2.0 and moisture >= 80.0):
        return "AWAS"
    if delta_tilt >= 1.0 or moisture >= 80.0:
        return "SIAGA"
    if moisture >= 60.0:
        return "WASPADA"
    return "AMAN"


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print(f"[ESP32-SIM] Terhubung ke {config.MQTT_BROKER}:{config.MQTT_PORT}")
        client.subscribe(config.MQTT_TOPIC_CONTROL, qos=1)
        print(f"[ESP32-SIM] Subscribe kontrol: {config.MQTT_TOPIC_CONTROL}")
    else:
        print(f"[ESP32-SIM] Gagal konek: {reason_code}")


def on_message(client, userdata, msg):
    print(
        f"[ESP32-SIM] Perintah diterima pada {msg.topic}: "
        f"{msg.payload.decode('utf-8', errors='replace')}"
    )


def main():
    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"esp32-sim-{uuid.uuid4().hex[:6]}",
    )
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(config.MQTT_BROKER, config.MQTT_PORT, keepalive=60)
    client.loop_start()

    try:
        while True:
            soil_raw = random.randint(1500, 2900)
            moisture = round(random.uniform(35.0, 85.0), 1)
            delta_pitch = round(random.uniform(0.05, 3.2), 2)
            delta_roll = round(random.uniform(0.05, 1.8), 2)
            delta_tilt = round((delta_pitch**2 + delta_roll**2) ** 0.5, 2)
            temperature = round(random.uniform(25.0, 31.5), 1)
            pressure = round(random.uniform(1005.0, 1013.0), 1)
            status = determine_status(moisture, delta_tilt)

            payload = {
                "soil_raw": soil_raw,
                "moisture": moisture,
                "delta_tilt": delta_tilt,
                "delta_pitch": delta_pitch,
                "delta_roll": delta_roll,
                "temperature": temperature,
                "pressure": pressure,
                "status": status,
            }

            client.publish(config.MQTT_TOPIC_SENSOR, json.dumps(payload), qos=1)
            print(f"[ESP32-SIM] Publish -> {json.dumps(payload)}")
            time.sleep(2)
    except KeyboardInterrupt:
        print("\n[ESP32-SIM] Dihentikan.")
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()

