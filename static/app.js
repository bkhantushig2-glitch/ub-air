// Chart.js rendering for UB Air. Each page defines its own data globals,
// then calls the matching render function.

const BLUE = "#2563eb";
const RED = "#dc2626";
const GREY = "#94a3b8";

const baseOptions = {
  responsive: true,
  plugins: { legend: { display: false } },
  scales: { y: { beginAtZero: true, title: { display: true, text: "PM2.5 (µg/m³)" } } },
};

// --- dashboard: last 48h sparkline ---
function renderHistoryChart() {
  const el = document.getElementById("historyChart");
  if (!el || typeof history48h === "undefined") return;
  new Chart(el, {
    type: "line",
    data: {
      labels: history48h.map((d) => d.time.slice(5, 16)),
      datasets: [{
        data: history48h.map((d) => d.pm2_5),
        borderColor: BLUE, backgroundColor: "rgba(37,99,235,0.1)",
        fill: true, tension: 0.3, pointRadius: 0, borderWidth: 2,
      }],
    },
    options: baseOptions,
  });
}

// --- forecast page: recent actual + predicted point + reference forecast ---
function renderForecastChart() {
  const el = document.getElementById("forecastChart");
  if (!el || typeof actualSeries === "undefined") return;

  const labels = actualSeries.map((d) => d.time);
  const refStart = labels.length;
  referenceSeries.forEach((d) => labels.push(d.time));
  if (!labels.includes(predictedPoint.time)) labels.push(predictedPoint.time);

  const actualData = actualSeries.map((d) => d.pm2_5);

  const refData = new Array(actualData.length).fill(null);
  referenceSeries.forEach((d) => refData.push(d.pm2_5));

  const predData = new Array(labels.length).fill(null);
  predData[labels.indexOf(predictedPoint.time)] = predictedPoint.pm2_5;

  new Chart(el, {
    type: "line",
    data: {
      labels: labels,
      datasets: [
        {
          label: "Measured", data: actualData,
          borderColor: BLUE, backgroundColor: "rgba(37,99,235,0.1)",
          fill: true, tension: 0.3, pointRadius: 0, borderWidth: 2,
        },
        {
          label: "Open-Meteo forecast", data: refData,
          borderColor: GREY, borderDash: [5, 4], pointRadius: 0,
          borderWidth: 2, tension: 0.3,
        },
        {
          label: "Our 24h prediction", data: predData,
          borderColor: RED, backgroundColor: RED,
          pointRadius: 6, pointHoverRadius: 8, showLine: false,
        },
      ],
    },
    options: { ...baseOptions, plugins: { legend: { display: true } } },
  });
}

// --- dashboard: "ask about today's air" box ---
async function askAir() {
  const input = document.getElementById("askInput");
  const button = document.getElementById("askButton");
  const answer = document.getElementById("askAnswer");
  if (!input || !input.value.trim()) return;

  button.disabled = true;
  answer.hidden = false;
  answer.className = "ask-answer loading";
  answer.textContent = "Thinking...";

  try {
    const res = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: input.value.trim() }),
    });
    const data = await res.json();
    if (res.ok) {
      answer.className = "ask-answer";
      answer.textContent = data.answer;
    } else {
      answer.className = "ask-answer error";
      answer.textContent = data.error || "Something went wrong. Please try again.";
    }
  } catch (e) {
    answer.className = "ask-answer error";
    answer.textContent = "Could not reach the server. Please try again.";
  } finally {
    button.disabled = false;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  const input = document.getElementById("askInput");
  if (input) {
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter") askAir();
    });
  }
});

// --- trends page: daily, monthly, diurnal ---
function renderTrendCharts() {
  const daily = document.getElementById("dailyChart");
  if (daily && typeof dailyData !== "undefined") {
    new Chart(daily, {
      type: "line",
      data: {
        labels: dailyData.map((d) => d.date),
        datasets: [{
          data: dailyData.map((d) => d.pm2_5),
          borderColor: BLUE, pointRadius: 0, borderWidth: 1, tension: 0.2,
        }],
      },
      options: { ...baseOptions, scales: { ...baseOptions.scales,
        x: { ticks: { maxTicksLimit: 8 } } } },
    });
  }

  const monthly = document.getElementById("monthlyChart");
  if (monthly && typeof monthlyData !== "undefined") {
    new Chart(monthly, {
      type: "bar",
      data: {
        labels: monthlyData.map((d) => d.month),
        datasets: [{
          data: monthlyData.map((d) => d.pm2_5),
          backgroundColor: monthlyData.map((d) =>
            [10, 11, 12, 1, 2, 3].includes(monthlyData.indexOf(d) + 1) ? RED : "#16a34a"),
        }],
      },
      options: baseOptions,
    });
  }

  const diurnal = document.getElementById("diurnalChart");
  if (diurnal && typeof diurnalData !== "undefined") {
    new Chart(diurnal, {
      type: "line",
      data: {
        labels: diurnalData.map((d) => d.hour + ":00"),
        datasets: [{
          data: diurnalData.map((d) => d.pm2_5),
          borderColor: RED, backgroundColor: "rgba(220,38,38,0.1)",
          fill: true, tension: 0.4, pointRadius: 2, borderWidth: 2,
        }],
      },
      options: baseOptions,
    });
  }
}
