import csv
import io
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Dict, Iterator, List, Optional

import config


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """Membuka koneksi ke database SQLite dan memastikan koneksi ditutup setelah selesai."""
    conn = sqlite3.connect(config.DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Inisialisasi tabel sensor_logs dan control_logs jika belum ada."""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sensor_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                soil_raw INTEGER NOT NULL,
                moisture REAL NOT NULL,
                delta_tilt REAL NOT NULL,
                delta_pitch REAL NOT NULL,
                delta_roll REAL NOT NULL,
                temperature REAL NOT NULL,
                pressure REAL NOT NULL,
                status TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_sensor_logs_timestamp
            ON sensor_logs (timestamp DESC)
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS control_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                command TEXT NOT NULL,
                payload TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'dashboard'
            )
            """
        )
        conn.commit()


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def insert_sensor_reading(data: Dict[str, Any]) -> int:
    """Menyimpan satu data pembacaan sensor ESP32 ke SQLite."""
    timestamp = str(data.get("timestamp") or _now_str())
    status = str(data.get("status", "AMAN")).strip().upper()

    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO sensor_logs (
                timestamp, soil_raw, moisture, delta_tilt,
                delta_pitch, delta_roll, temperature, pressure, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                timestamp,
                int(data.get("soil_raw", 0)),
                float(data.get("moisture", 0.0)),
                float(data.get("delta_tilt", 0.0)),
                float(data.get("delta_pitch", 0.0)),
                float(data.get("delta_roll", 0.0)),
                float(data.get("temperature", 0.0)),
                float(data.get("pressure", 0.0)),
                status,
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def get_latest_reading() -> Optional[Dict[str, Any]]:
    """Mengambil pembacaan sensor terbaru."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM sensor_logs ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return dict(row) if row else None


def get_sensor_history(
    limit: int = 100, status: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Mengambil riwayat pembacaan sensor (urutan terbaru lebih dulu)."""
    safe_limit = max(1, min(int(limit), 2000))
    with get_connection() as conn:
        if status and status.upper() != "ALL":
            rows = conn.execute(
                """
                SELECT * FROM sensor_logs
                WHERE UPPER(status) = UPPER(?)
                ORDER BY id DESC LIMIT ?
                """,
                (status.strip(), safe_limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM sensor_logs ORDER BY id DESC LIMIT ?",
                (safe_limit,),
            ).fetchall()
        return [dict(r) for r in rows]


def get_sensor_stats() -> Dict[str, Any]:
    """Mengambil ringkasan statistik pembacaan sensor dan distribusi status."""
    with get_connection() as conn:
        agg = conn.execute(
            """
            SELECT
                COUNT(*) AS total_records,
                COALESCE(MAX(moisture), 0) AS max_moisture,
                COALESCE(AVG(moisture), 0) AS avg_moisture,
                COALESCE(MAX(delta_tilt), 0) AS max_delta_tilt,
                COALESCE(AVG(temperature), 0) AS avg_temperature
            FROM sensor_logs
            """
        ).fetchone()

        status_rows = conn.execute(
            """
            SELECT UPPER(status) AS status, COUNT(*) AS count
            FROM sensor_logs
            GROUP BY UPPER(status)
            """
        ).fetchall()

        counts = {row["status"]: row["count"] for row in status_rows}
        return {
            "total_records": agg["total_records"] if agg else 0,
            "max_moisture": round(float(agg["max_moisture"]), 2) if agg else 0.0,
            "avg_moisture": round(float(agg["avg_moisture"]), 2) if agg else 0.0,
            "max_delta_tilt": round(float(agg["max_delta_tilt"]), 2) if agg else 0.0,
            "avg_temperature": round(float(agg["avg_temperature"]), 2) if agg else 0.0,
            "status_counts": counts,
        }


def insert_control_log(command: str, payload: str, source: str = "dashboard") -> int:
    """Mencatat perintah kontrol yang dikirim ke ESP32."""
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO control_logs (timestamp, command, payload, source)
            VALUES (?, ?, ?, ?)
            """,
            (_now_str(), command, payload, source),
        )
        conn.commit()
        return int(cursor.lastrowid)


def get_control_history(limit: int = 20) -> List[Dict[str, Any]]:
    """Mengambil riwayat perintah kontrol terbaru."""
    safe_limit = max(1, min(int(limit), 200))
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM control_logs ORDER BY id DESC LIMIT ?",
            (safe_limit,),
        ).fetchall()
        return [dict(r) for r in rows]


def export_sensor_csv(status: Optional[str] = None) -> str:
    """Mengekspor seluruh riwayat sensor_logs ke format string CSV."""
    with get_connection() as conn:
        if status and status.upper() != "ALL":
            rows = conn.execute(
                """
                SELECT id, timestamp, soil_raw, moisture, delta_tilt,
                       delta_pitch, delta_roll, temperature, pressure, status
                FROM sensor_logs
                WHERE UPPER(status) = UPPER(?)
                ORDER BY id DESC
                """,
                (status.strip(),),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, timestamp, soil_raw, moisture, delta_tilt,
                       delta_pitch, delta_roll, temperature, pressure, status
                FROM sensor_logs
                ORDER BY id DESC
                """
            ).fetchall()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "id",
            "timestamp",
            "soil_raw",
            "moisture",
            "delta_tilt",
            "delta_pitch",
            "delta_roll",
            "temperature",
            "pressure",
            "status",
        ]
    )
    for row in rows:
        writer.writerow(
            [
                row["id"],
                row["timestamp"],
                row["soil_raw"],
                row["moisture"],
                row["delta_tilt"],
                row["delta_pitch"],
                row["delta_roll"],
                row["temperature"],
                row["pressure"],
                row["status"],
            ]
        )
    return output.getvalue()
