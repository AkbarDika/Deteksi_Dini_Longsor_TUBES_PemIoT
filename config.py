import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# Konfigurasi Database SQLite
DB_PATH = os.environ.get("LANDSLIDE_DB_PATH", os.path.join(BASE_DIR, "landslide_data.db"))

# Konfigurasi MQTT Broker & Topic
MQTT_BROKER = os.environ.get("MQTT_BROKER", "broker.emqx.io")
MQTT_PORT = int(os.environ.get("MQTT_PORT", 1883))
MQTT_KEEPALIVE = 60
MQTT_TOPIC_SENSOR = os.environ.get("MQTT_TOPIC_SENSOR", "iot/longsor/sensor")
MQTT_TOPIC_CONTROL = os.environ.get("MQTT_TOPIC_CONTROL", "iot/longsor/control")

# Konfigurasi Flask
SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "landslide-ews-secret-key")
HOST = os.environ.get("FLASK_HOST", "0.0.0.0")
PORT = int(os.environ.get("FLASK_PORT", 5000))
DEBUG = os.environ.get("FLASK_DEBUG", "false").lower() == "true"

