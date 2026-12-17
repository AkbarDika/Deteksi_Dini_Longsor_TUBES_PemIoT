# Landslide Early Warning System — IoT Web Dashboard (Flask + MQTT + SQLite)

Dashboard web real-time berbasis **Python Flask** untuk sistem peringatan dini tanah longsor (*Landslide Early Warning System*) yang terintegrasi dengan mikrokontroler **ESP32** melalui protokol **MQTT**.

## Arsitektur & Konfigurasi
- **Backend:** Python Flask + `paho-mqtt` + REST API polling setiap 2 detik
- **Database:** SQLite (`landslide_data.db`) untuk menyimpan riwayat sensor (`sensor_logs`) dan riwayat perintah kontrol (`control_logs`)
- **MQTT Broker:** `broker.emqx.io` (Port `1883`)
  - Subscribe (Data ESP32): `iot/longsor/sensor`
  - Publish (Kontrol ke ESP32): `iot/longsor/control`

## Format JSON Sensor ESP32 (`iot/longsor/sensor`)
```json
{
  "soil_raw": 2100,
  "moisture": 61.1,
  "delta_tilt": 1.45,
  "delta_pitch": 1.45,
  "delta_roll": 0.32,
  "temperature": 27.5,
  "pressure": 1008.2,
  "status": "SIAGA"
}
```

## Cara Menjalankan

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Jalankan server Flask:**
   ```bash
   python app.py
   ```
   Buka browser ke `http://localhost:5000`.

3. **(Opsional) Uji dengan Simulator ESP32:**
   Di terminal terpisah, jalankan:
   ```bash
   python simulate_esp32.py
   ```
   Simulator akan mengirim data sensor setiap 2 detik ke `iot/longsor/sensor` dan mendengarkan perintah kontrol di `iot/longsor/control`.

## Endpoint REST API
- `GET /api/dashboard` — Data gabungan untuk polling 2 detik (`latest`, `history`, `stats`, `mqtt`, `controls`)
- `GET /api/latest` — Pembacaan sensor terbaru
- `GET /api/history?limit=100&status=ALL` — Riwayat pembacaan sensor
- `GET /api/stats` — Ringkasan statistik
- `POST /api/control` — Kirim perintah kontrol ke `iot/longsor/control` (`{"command": "BUZZER_ON", "value": true}`)
- `GET /api/export/csv` — Unduh riwayat log sensor dalam format CSV

