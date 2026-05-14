# UB Air

**Live air-quality web app for Ulaanbaatar** — current conditions, a 24-hour PM2.5
forecast from a machine-learning model, historical trends, dust-storm detection, and
plain-language health advice.

Built as the capstone for *AI First Agentic Development* (AUM). It grows out of a
Modern Topics in Data Science research project — a PM2.5 forecasting notebook — and
turns it into a deployed tool anyone in the city can use.

---

## Why

Ulaanbaatar has one of the worst winter air-pollution problems in the world. From
October to March, coal stoves in the ger districts combine with a strong valley
temperature inversion and hourly PM2.5 runs far past WHO safe limits. A research
notebook proved a 24-hour forecast was possible; UB Air makes that forecast — and the
context around it — something a person can actually open on their phone.

## Features

- **Live dashboard** — current PM2.5, PM10, SO₂, NO₂, CO, ozone, dust and US AQI,
  colour-coded to health categories, with a 48-hour trend chart.
- **24-hour forecast** — a Random Forest model predicts tomorrow's PM2.5, charted
  against recent readings and Open-Meteo's own short-range forecast.
- **Historical trends** — 3.5 years of data: daily means, the monthly cycle,
  heating- vs non-heating-season comparison, and the heating-season daily cycle.
- **Dust-storm watch** — detects likely Gobi dust events from the PM10/PM2.5 ratio
  and modelled dust concentration.
- **Plain-language clarity** — every pollutant card explains what it is and shows a
  good/moderate/high status chip; a visual scale shows where today sits.
- **Health advice** — specific, actionable guidance based on current and forecast
  levels.
- **AI assistant (Groq)** — a plain-English summary of current conditions, plus an
  "ask about today's air" box that answers free-text questions, grounded in the live
  readings. Degrades gracefully when no API key is set.
- **JSON API** — `/api/current`, `/api/forecast`, `/api/trends`, `/api/ask`,
  `/api/health`.

## Tech stack

| Layer | Choice |
|---|---|
| Backend | Python + Flask |
| ML | scikit-learn Random Forest (24h-ahead PM2.5) |
| AI assistant | Groq API (Llama 3.1) — summary + grounded Q&A |
| Data | Open-Meteo Air Quality + Weather APIs (no API key) |
| Persistence | SQLite (cached readings + forecast log) |
| Frontend | Server-rendered Jinja templates + Chart.js |
| Deployment | Render (gunicorn) |

## Architecture

```
Open-Meteo APIs  ->  air/openmeteo.py   live data fetch (no API key)
                       |
                     air/features.py    feature engineering (shared with training)
                       |
        +--------------+----------------+
        |                               |
  air/model.py                    air/trends.py
  Random Forest, 24h forecast     3.5-year history aggregates
        |                               |
  air/aqi.py    health bands, pollutant info, dust detection, advice
        |
  air/assistant.py   Groq AI: grounded summary + Q&A (optional layer)
        |
  air/db.py     SQLite: cached readings + forecast log
        |
     app.py     Flask routes + JSON API + error handling
        |
  templates/ + static/   server-rendered pages, Chart.js
```

`train_model.py` builds `model.joblib` offline from the cached dataset in `data/`.
`air/features.py` is shared by training and live inference so the model always sees
the same features in the same order.

## Local setup

Requires Python 3.9+.

```bash
# 1. install dependencies
pip install -r requirements.txt

# 2. build the forecast model (reads data/, writes model.joblib + model_card.json)
python3 train_model.py

# 3. (optional) enable the AI assistant
cp .env.example .env      # then paste your Groq API key into .env
# without this, the app still runs fully — the AI features are simply hidden

# 4. run the app
gunicorn app:app          # production server
# or, for development:
python3 app.py            # http://127.0.0.1:5000
```

### Environment variables

| Variable | Required | Purpose |
|---|---|---|
| `GROQ_API_KEY` | No | Enables the AI summary and the "ask about today's air" box. Free key from [console.groq.com](https://console.groq.com/keys). |
| `GROQ_MODEL` | No | Groq model to use. Defaults to `llama-3.1-8b-instant`. |

Loaded from a local `.env` file (gitignored) or the host's environment. The app is
fully functional without them.

## API documentation

All endpoints return JSON. Live endpoints return `503` if Open-Meteo is unreachable.

| Endpoint | Method | Returns |
|---|---|---|
| `/api/current` | GET | Current snapshot + health category + dust status + advice + the 24h forecast |
| `/api/forecast` | GET | 24h PM2.5 forecast: predicted value, current value, chart series |
| `/api/trends` | GET | Historical aggregates: daily / monthly / diurnal / seasonal |
| `/api/ask` | POST | Body `{"question": "..."}` → `{"answer": "..."}`. Groq-backed, grounded in live data. `503` if no API key is configured. |
| `/api/health` | GET | `{"status": "ok"}` — health check for the deployment platform |

Example:

```bash
curl https://<your-app>.onrender.com/api/forecast
```

```json
{
  "predicted_pm25": 12.1,
  "pm25_now": 24.8,
  "based_on_time": "2026-05-14 17:00",
  "target_time": "2026-05-15 17:00"
}
```

## Model card

| | |
|---|---|
| Algorithm | Random Forest regressor (scikit-learn) |
| Task | Predict PM2.5 24 hours ahead, hourly |
| Training data | ~32,000 hourly rows, Sept 2022 – Apr 2026 (Open-Meteo) |
| Features | 28 — PM2.5 lags (1–168 h), rolling stats, weather, cyclic calendar features, a temperature-inversion proxy |
| Test RMSE | ~20.5 µg/m³ |
| Test MAE | ~14.9 µg/m³ |
| Test R² | ~0.62 |
| Baseline | ~19% lower RMSE than a persistence ("tomorrow = today") baseline |

Evaluated on a time-based split with the most recent winter held out. Full detail
is on the app's **/about** page.

### Limitations

- Open-Meteo data is reanalysis/forecast on a ~40 km grid — city-wide, not
  neighbourhood-level.
- Only a few winters of training data; rare extreme events are harder to predict.
- Forecasts a single point 24h ahead, not the full hourly curve.

## Advanced Claude Code features

This project uses two of the course's advanced features:

1. **Project Skill** — `.claude/skills/ub-air-quality/SKILL.md` encodes air-quality
   domain expertise (WHO/US AQI thresholds, UB inversion physics, dust-detection
   rules, health-advice principles, the model's feature design) so development stays
   scientifically consistent.
2. **MCP server** — `mcp-server/server.py` exposes the live data and forecast as MCP
   tools (`get_current_air_quality`, `forecast_pm25`, `get_historical_stats`),
   connecting the Open-Meteo service to Claude. It implements the MCP stdio protocol
   directly, with no dependencies. See `mcp-server/README.md`.

## Deployment

Deployed on Render. `render.yaml` and `Procfile` are included:

- Build: `pip install -r requirements.txt`
- Start: `gunicorn app:app`
- Health check: `/api/health`

`model.joblib` and the dataset are committed, so no training happens at build time.

To enable the AI assistant in production, add `GROQ_API_KEY` (and optionally
`GROQ_MODEL`) in the Render dashboard under **Environment**. Without it, the deployed
app still works — the AI features are just hidden.

## Project layout

```
ub-air/
├── app.py                 Flask app: routes, JSON API, error handling
├── train_model.py         offline: build model.joblib from data/
├── model.joblib           trained Random Forest (committed)
├── air/                   application package
│   ├── openmeteo.py        live Open-Meteo fetch
│   ├── features.py         feature engineering (shared: training + inference)
│   ├── model.py            model loading + 24h prediction
│   ├── aqi.py              health categories, pollutant info, dust detection, advice
│   ├── assistant.py        Groq AI: grounded summary + Q&A
│   ├── trends.py           historical aggregates
│   └── db.py               SQLite persistence
├── templates/             Jinja templates
├── static/                CSS + Chart.js rendering
├── data/                  cached Open-Meteo dataset
├── .claude/skills/         project Skill  (advanced feature 1)
└── mcp-server/             MCP server     (advanced feature 2)
```
