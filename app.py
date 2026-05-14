"""UB Air - live air-quality web app for Ulaanbaatar.

Routes:
  /            live dashboard (current conditions + 24h forecast + advice)
  /forecast    detailed 24h PM2.5 forecast from the Random Forest model
  /trends      historical air-quality trends (3.5 years of data)
  /about       architecture + model card
  /api/*       JSON endpoints
"""
import logging

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

load_dotenv()  # load GROQ_API_KEY etc. from a local .env file if present

from air import assistant, db, model, trends
from air.aqi import (POLLUTANT_INFO, dust_storm_status, headline, health_advice,
                     pm25_category, pollutant_status, scale_position, us_aqi_category)
from air.openmeteo import OpenMeteoError

# Dashboard cards, in display order. (key, unit)
_CARD_KEYS = [
    ("pm10", "µg/m³"), ("us_aqi", "score"), ("sulphur_dioxide", "µg/m³"),
    ("nitrogen_dioxide", "µg/m³"), ("carbon_monoxide", "µg/m³"), ("ozone", "µg/m³"),
    ("dust", "µg/m³"), ("temperature_2m", "°C"),
]


def _pollutant_cards(snapshot):
    """Build the dashboard pollutant cards with explanations and status chips."""
    cards = []
    for key, unit in _CARD_KEYS:
        value = snapshot.get(key)
        cards.append({
            "name": POLLUTANT_INFO[key]["name"],
            "what": POLLUTANT_INFO[key]["what"],
            "value": value,
            "unit": unit,
            "status": pollutant_status(key, value),
        })
    return cards

app = Flask(__name__)
log = logging.getLogger("ub_air")

db.init_db()


def _enrich(snapshot, forecast):
    """Attach health categories, dust status and advice to raw live data."""
    pm = snapshot.get("pm2_5")
    forecast_pm = forecast["predicted_pm25"] if forecast else None
    category = pm25_category(pm)
    return {
        "snapshot": snapshot,
        "forecast": forecast,
        "category": category,
        "headline": headline(pm, category),
        "scale_pos": scale_position(pm),
        "us_aqi_label": us_aqi_category(snapshot.get("us_aqi")),
        "dust": dust_storm_status(snapshot.get("pm10"), pm, snapshot.get("dust")),
        "advice": health_advice(pm, forecast_pm),
        "cards": _pollutant_cards(snapshot),
    }


# ---------------------------------------------------------------- pages

@app.route("/")
def index():
    stale = False
    try:
        snapshot, forecast = model.live_overview()
        db.cache_reading(snapshot)
        if forecast:
            db.log_forecast(forecast["based_on_time"], forecast["target_time"],
                            forecast["predicted_pm25"], forecast["pm25_now"])
    except OpenMeteoError as exc:
        log.warning("live fetch failed: %s", exc)
        snapshot = db.last_cached_reading()
        forecast = None
        stale = True
        if snapshot is None:
            return render_template("error.html",
                                   message="Air-quality data is temporarily unavailable. "
                                           "Please try again in a few minutes."), 503

    enriched = _enrich(snapshot, forecast)
    ai_summary = None
    if not stale:
        ai_summary = assistant.summarize(snapshot, forecast, enriched["category"],
                                         enriched["dust"], enriched["advice"])
    return render_template("index.html", stale=stale, ai_summary=ai_summary,
                           ai_available=assistant.is_available(), **enriched)


@app.route("/forecast")
def forecast_page():
    try:
        forecast = model.predict_24h()
    except OpenMeteoError as exc:
        log.warning("forecast fetch failed: %s", exc)
        return render_template("error.html",
                               message="Could not reach the air-quality data source. "
                                       "The forecast needs live data - please retry shortly."), 503
    except FileNotFoundError:
        return render_template("error.html",
                               message="The forecast model is not available on this server."), 500

    db.log_forecast(forecast["based_on_time"], forecast["target_time"],
                    forecast["predicted_pm25"], forecast["pm25_now"])
    return render_template(
        "forecast.html",
        forecast=forecast,
        category=pm25_category(forecast["predicted_pm25"]),
        now_category=pm25_category(forecast["pm25_now"]),
        advice=health_advice(forecast["pm25_now"], forecast["predicted_pm25"]),
        card=model.model_card(),
        past_forecasts=db.recent_forecasts(10),
    )


@app.route("/trends")
def trends_page():
    try:
        data = trends.get_trends()
    except Exception as exc:  # data file problems - degrade gracefully
        log.error("trends failed: %s", exc)
        return render_template("error.html",
                               message="Historical trend data could not be loaded."), 500
    return render_template("trends.html", trends=data)


@app.route("/about")
def about_page():
    return render_template("about.html", card=model.model_card(),
                           trends_meta=trends.get_trends())


# ---------------------------------------------------------------- JSON API

@app.route("/api/current")
def api_current():
    try:
        snapshot, forecast = model.live_overview()
    except OpenMeteoError as exc:
        return jsonify(error=str(exc)), 503
    return jsonify(_enrich(snapshot, forecast))


@app.route("/api/forecast")
def api_forecast():
    try:
        return jsonify(model.predict_24h())
    except OpenMeteoError as exc:
        return jsonify(error=str(exc)), 503
    except FileNotFoundError as exc:
        return jsonify(error=str(exc)), 500


@app.route("/api/trends")
def api_trends():
    return jsonify(trends.get_trends())


@app.route("/api/ask", methods=["POST"])
def api_ask():
    """Answer a visitor's free-text question, grounded in current live data."""
    if not assistant.is_available():
        return jsonify(error="The AI assistant is not configured on this server."), 503

    question = (request.get_json(silent=True) or {}).get("question", "").strip()
    if not question:
        return jsonify(error="Please type a question."), 400

    try:
        snapshot, forecast = model.live_overview()
    except OpenMeteoError as exc:
        return jsonify(error=f"Could not load current air data: {exc}"), 503

    enriched = _enrich(snapshot, forecast)
    answer = assistant.ask(question, snapshot, forecast, enriched["category"],
                           enriched["dust"], enriched["advice"])
    if answer is None:
        return jsonify(error="The AI assistant is temporarily unavailable. "
                             "Please try again shortly."), 503
    return jsonify(answer=answer)


@app.route("/api/health")
def api_health():
    return jsonify(status="ok")


# ---------------------------------------------------------------- errors

@app.errorhandler(404)
def not_found(_):
    return render_template("error.html", message="Page not found."), 404


@app.errorhandler(500)
def server_error(_):
    return render_template("error.html",
                           message="Something went wrong on our end."), 500


if __name__ == "__main__":
    app.run(debug=True, port=5000)
