const POLL_INTERVAL_MS = 2000;

let moistureTiltChart = null;
let orientationChart = null;

function statusClass(status) {
  const s = (status || "AMAN").toUpperCase();
  if (s === "BAHAYA" || s === "AWAS") return "bahaya";
  if (s === "SIAGA") return "siaga";
  if (s === "WASPADA") return "waspada";
  return "aman";
}

function formatNum(val, digits = 2) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "--";
  return Number(val).toFixed(digits);
}

function initCharts() {
  const gridColor = "rgba(148, 163, 184, 0.1)";
  const tickColor = "#94a3b8";

  const ctx1 = document.getElementById("moistureTiltChart").getContext("2d");
  moistureTiltChart = new Chart(ctx1, {
    type: "line",
    data: {
      labels: [],
      datasets: [
        {
          label: "Moisture (%)",
          data: [],
          borderColor: "#38bdf8",
          backgroundColor: "rgba(56, 189, 248, 0.14)",
          tension: 0.3,
          fill: true,
          yAxisID: "y",
          pointRadius: 2,
        },
        {
          label: "Δ Tilt (°)",
          data: [],
          borderColor: "#f97316",
          backgroundColor: "rgba(249, 115, 22, 0.12)",
          tension: 0.3,
          fill: false,
          yAxisID: "y1",
          pointRadius: 2,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { labels: { color: "#e2e8f0" } },
      },
      scales: {
        x: {
          ticks: { color: tickColor, maxTicksLimit: 8 },
          grid: { color: gridColor },
        },
        y: {
          type: "linear",
          position: "left",
          min: 0,
          max: 100,
          ticks: { color: "#38bdf8" },
          grid: { color: gridColor },
          title: { display: true, text: "Moisture (%)", color: "#38bdf8" },
        },
        y1: {
          type: "linear",
          position: "right",
          ticks: { color: "#f97316" },
          grid: { drawOnChartArea: false },
          title: { display: true, text: "Δ Tilt (°)", color: "#f97316" },
        },
      },
    },
  });

  const ctx2 = document.getElementById("orientationChart").getContext("2d");
  orientationChart = new Chart(ctx2, {
    type: "line",
    data: {
      labels: [],
      datasets: [
        {
          label: "Δ Pitch (°)",
          data: [],
          borderColor: "#a78bfa",
          tension: 0.3,
          pointRadius: 2,
        },
        {
          label: "Δ Roll (°)",
          data: [],
          borderColor: "#34d399",
          tension: 0.3,
          pointRadius: 2,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { labels: { color: "#e2e8f0" } },
      },
      scales: {
        x: {
          ticks: { color: tickColor, maxTicksLimit: 8 },
          grid: { color: gridColor },
        },
        y: {
          ticks: { color: tickColor },
          grid: { color: gridColor },
          title: { display: true, text: "Sudut (°)", color: tickColor },
        },
      },
    },
  });
}

function updateMqttBadge(mqtt) {
  const badge = document.getElementById("mqttBadge");
  const text = document.getElementById("mqttBadgeText");
  if (!mqtt) return;

  if (mqtt.connected) {
    badge.className = "status-pill connected";
    text.textContent = `MQTT Connected (${mqtt.messages_received || 0} msg)`;
  } else {
    badge.className = "status-pill disconnected";
    text.textContent = mqtt.last_error ? `MQTT Offline` : "MQTT Reconnecting...";
  }
}

function updateLatestAndStats(latest, stats) {
  const banner = document.getElementById("alertBanner");
  const statusEl = document.getElementById("currentStatus");
  const lastUpdateEl = document.getElementById("lastUpdateText");

  if (stats) {
    document.getElementById("statTotalRecords").textContent = stats.total_records ?? 0;
    document.getElementById("statMaxMoisture").textContent = `${formatNum(stats.max_moisture, 1)}%`;
    document.getElementById("statMaxTilt").textContent = `${formatNum(stats.max_delta_tilt, 2)}°`;
    document.getElementById("statAvgTemp").textContent = formatNum(stats.avg_temperature, 1);
  }

  if (!latest) {
    statusEl.textContent = "MENUNGGU DATA";
    lastUpdateEl.textContent = "Belum ada data sensor masuk";
    return;
  }

  const cls = statusClass(latest.status);
  banner.className = `alert-banner status-${cls}`;
  statusEl.textContent = (latest.status || "AMAN").toUpperCase();
  lastUpdateEl.textContent = `Update terakhir: ${latest.timestamp}`;

  const moistureVal = Math.max(0, Math.min(100, Number(latest.moisture || 0)));
  document.getElementById("valMoisture").textContent = formatNum(latest.moisture, 1);
  document.getElementById("moistureBar").style.width = `${moistureVal}%`;
  document.getElementById("valSoilRaw").textContent = latest.soil_raw ?? "--";
  document.getElementById("valDeltaTilt").textContent = formatNum(latest.delta_tilt, 2);
  document.getElementById("valDeltaPitch").textContent = formatNum(latest.delta_pitch, 2);
  document.getElementById("valDeltaRoll").textContent = formatNum(latest.delta_roll, 2);
  document.getElementById("valTemp").textContent = formatNum(latest.temperature, 1);
  document.getElementById("valPressure").textContent = formatNum(latest.pressure, 1);
}

function updateCharts(history) {
  if (!Array.isArray(history)) return;
  const ordered = [...history].reverse();
  const labels = ordered.map((item) => (item.timestamp || "").slice(11, 19));

  moistureTiltChart.data.labels = labels;
  moistureTiltChart.data.datasets[0].data = ordered.map((i) => i.moisture);
  moistureTiltChart.data.datasets[1].data = ordered.map((i) => i.delta_tilt);
  moistureTiltChart.update("none");

  orientationChart.data.labels = labels;
  orientationChart.data.datasets[0].data = ordered.map((i) => i.delta_pitch);
  orientationChart.data.datasets[1].data = ordered.map((i) => i.delta_roll);
  orientationChart.update("none");
}

function updateHistoryTable(history) {
  const tbody = document.getElementById("historyTableBody");
  if (!Array.isArray(history) || history.length === 0) {
    tbody.innerHTML = '<tr><td colspan="9" class="empty-row">Tidak ada data untuk filter ini.</td></tr>';
    return;
  }

  tbody.innerHTML = history
    .map((row) => {
      const cls = statusClass(row.status);
      return `
        <tr>
          <td>${row.timestamp}</td>
          <td><span class="badge badge-${cls}">${row.status}</span></td>
          <td>${row.soil_raw}</td>
          <td>${formatNum(row.moisture, 1)}%</td>
          <td>${formatNum(row.delta_tilt, 2)}°</td>
          <td>${formatNum(row.delta_pitch, 2)}°</td>
          <td>${formatNum(row.delta_roll, 2)}°</td>
          <td>${formatNum(row.temperature, 1)}°C</td>
          <td>${formatNum(row.pressure, 1)} hPa</td>
        </tr>
      `;
    })
    .join("");
}

function updateBuzzerModeUI(controls) {
  const badge = document.getElementById("buzzerModeBadge");
  const toggle = document.getElementById("autoBuzzerToggle");
  if (!badge || !toggle || !Array.isArray(controls)) return;

  const buzzerCmd = controls.find((c) =>
    ["BUZZER_AUTO", "BUZZER_ON", "BUZZER_OFF", "BUZZER_MUTE"].includes(
      (c.command || "").toUpperCase()
    )
  );

  const cmd = buzzerCmd ? buzzerCmd.command.toUpperCase() : "BUZZER_AUTO";
  if (cmd === "BUZZER_ON") {
    badge.textContent = "Mode: Manual ON (Override)";
    badge.className = "buzzer-mode-badge mode-manual-on";
    toggle.checked = false;
  } else if (cmd === "BUZZER_OFF" || cmd === "BUZZER_MUTE") {
    badge.textContent = "Mode: Nonaktif / Mute";
    badge.className = "buzzer-mode-badge mode-manual-off";
    toggle.checked = false;
  } else {
    badge.textContent = "Mode: Otomatis (Saat AWAS)";
    badge.className = "buzzer-mode-badge mode-auto";
    toggle.checked = true;
  }
}

function updateControlLogs(controls) {
  updateBuzzerModeUI(controls);
  const list = document.getElementById("controlLogList");
  if (!Array.isArray(controls) || controls.length === 0) {
    list.innerHTML = '<li class="empty-row">Belum ada perintah dikirim.</li>';
    return;
  }

  list.innerHTML = controls
    .map(
      (c) => `
      <li>
        <span><code>${c.command}</code></span>
        <span style="color: #94a3b8">${c.timestamp}</span>
      </li>
    `
    )
    .join("");
}

async function fetchDashboard() {
  const statusFilter = document.getElementById("statusFilter").value;
  document.getElementById("exportCsvBtn").href = `/api/export/csv?status=${encodeURIComponent(statusFilter)}`;

  try {
    const res = await fetch(`/api/dashboard?limit=40&status=${encodeURIComponent(statusFilter)}`);
    if (!res.ok) return;
    const data = await res.json();

    updateMqttBadge(data.mqtt);
    updateLatestAndStats(data.latest, data.stats);
    updateCharts(data.history);
    updateHistoryTable(data.history);
    updateControlLogs(data.controls);
  } catch (err) {
    console.error("Polling error:", err);
  }
}

async function sendControl(command, value = null) {
  const feedback = document.getElementById("controlFeedback");
  feedback.textContent = `Mengirim perintah ${command}...`;

  try {
    const res = await fetch("/api/control", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ command, value }),
    });
    const data = await res.json();
    feedback.textContent = data.message || "Perintah diproses.";
    if (data.controls) {
      updateControlLogs(data.controls);
    }
  } catch (err) {
    feedback.textContent = `Gagal mengirim perintah: ${err.message}`;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  initCharts();
  fetchDashboard();
  setInterval(fetchDashboard, POLL_INTERVAL_MS);

  document.getElementById("statusFilter").addEventListener("change", fetchDashboard);

  document.getElementById("autoBuzzerToggle").addEventListener("change", (e) => {
    if (e.target.checked) {
      sendControl("BUZZER_AUTO", true);
    } else {
      sendControl("BUZZER_OFF", false);
    }
  });

  document.getElementById("customControlForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const cmd = document.getElementById("customCommandInput").value.trim();
    const val = document.getElementById("customValueInput").value.trim();
    if (!cmd) return;
    sendControl(cmd, val === "" ? null : val);
    document.getElementById("customCommandInput").value = "";
    document.getElementById("customValueInput").value = "";
  });
});

