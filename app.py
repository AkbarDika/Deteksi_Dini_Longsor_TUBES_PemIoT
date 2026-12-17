import atexit
import logging
import os
from datetime import datetime

from flask import Flask, Response, jsonify, render_template, request

import config
import db
from mqtt_service import mqtt_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def create_app(start_mqtt: bool = True) -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = config.SECRET_KEY

    db.init_db()

    if start_mqtt:
        # Hindari inisialisasi ganda saat Werkzeug reloader aktif
        if not config.DEBUG or os.environ.get("WERKZEUG_RUN_MAIN") == "true":
            mqtt_service.start()
            atexit.register(mqtt_service.stop)

    @app.route("/")
    def index():
        return render_template(
            "index.html",
            mqtt_broker=config.MQTT_BROKER,
            mqtt_port=config.MQTT_PORT,
            topic_sensor=config.MQTT_TOPIC_SENSOR,
            topic_control=config.MQTT_TOPIC_CONTROL,
        )

    @app.route("/api/dashboard", methods=["GET"])
    def api_dashboard():
        limit = request.args.get("limit", default=50, type=int)
        status_filter = request.args.get("status", default="ALL", type=str)
        return jsonify(
            {
                "latest": db.get_latest_reading(),
                "history": db.get_sensor_history(limit=limit, status=status_filter),
                "stats": db.get_sensor_stats(),
                "mqtt": mqtt_service.get_status(),
                "controls": db.get_control_history(limit=10),
                "server_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    @app.route("/api/latest", methods=["GET"])
    def api_latest():
        return jsonify(
            {
                "latest": db.get_latest_reading(),
                "mqtt": mqtt_service.get_status(),
            }
        )

    @app.route("/api/history", methods=["GET"])
    def api_history():
        limit = request.args.get("limit", default=100, type=int)
        status_filter = request.args.get("status", default="ALL", type=str)
        return jsonify(
            {
                "history": db.get_sensor_history(limit=limit, status=status_filter),
            }
        )

    @app.route("/api/stats", methods=["GET"])
    def api_stats():
        return jsonify(db.get_sensor_stats())

    @app.route("/api/control", methods=["POST"])
    def api_control():
        body = request.get_json(silent=True) or {}
        command = str(body.get("command", "")).strip()
        value = body.get("value")

        if not command:
            return jsonify({"ok": False, "message": "Field 'command' wajib diisi."}), 400

        ok, message = mqtt_service.publish_control(
            command=command, value=value, source="dashboard"
        )
        return jsonify(
            {
                "ok": ok,
                "message": message,
                "command": command,
                "value": value,
                "controls": db.get_control_history(limit=10),
            }
        ), (200 if ok else 202)

    @app.route("/api/simulate", methods=["POST"])
    def api_simulate():
        """Endpoint opsional untuk menyuntikkan data uji ke SQLite saat testing offline."""
        body = request.get_json(silent=True) or {}
        sample = {
            "soil_raw": body.get("soil_raw", 2100),
            "moisture": body.get("moisture", 61.1),
            "delta_tilt": body.get("delta_tilt", 1.45),
            "delta_pitch": body.get("delta_pitch", 1.45),
            "delta_roll": body.get("delta_roll", 0.32),
            "temperature": body.get("temperature", 27.5),
            "pressure": body.get("pressure", 1008.2),
            "status": body.get("status", "SIAGA"),
        }
        row_id = db.insert_sensor_reading(sample)
        return jsonify({"ok": True, "id": row_id, "data": sample}), 201

    @app.route("/api/export/csv", methods=["GET"])
    def api_export_csv():
        status_filter = request.args.get("status", default="ALL", type=str)
        csv_content = db.export_sensor_csv(status=status_filter)
        filename = f"landslide_logs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        return Response(
            csv_content,
            mimetype="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Cache-Control": "no-store",
            },
        )

    return app


app = create_app(start_mqtt=True)

if __name__ == "__main__":
    app.run(host=config.HOST, port=config.PORT, debug=config.DEBUG)

