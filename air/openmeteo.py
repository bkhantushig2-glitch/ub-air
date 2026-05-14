"""Live data fetching from the Open-Meteo APIs (no API key required).

Same data source the forecast model was trained on. We pull ~10 days of recent
hourly history so the model has enough lag/rolling context to predict 24h ahead.
"""
import requests

# Ulaanbaatar
LAT, LON = 47.92, 106.92
TZ = "Asia/Ulaanbaatar"
TIMEOUT = 20

AQ_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
WX_URL = "https://api.open-meteo.com/v1/forecast"

AQ_VARS = "pm2_5,pm10,carbon_monoxide,nitrogen_dioxide,sulphur_dioxide,ozone,dust,us_aqi"
WX_VARS = ("temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,"
           "surface_pressure,boundary_layer_height,precipitation")


class OpenMeteoError(RuntimeError):
    """Raised when the Open-Meteo API cannot be reached or returns bad data."""


def _get(url, params):
    try:
        resp = requests.get(url, params=params, timeout=TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError) as exc:
        raise OpenMeteoError(f"Open-Meteo request failed: {exc}") from exc
    if "hourly" not in data:
        raise OpenMeteoError("Open-Meteo response missing 'hourly' block")
    return data


def fetch_air_quality(past_days=10, forecast_days=1):
    """Return the raw Open-Meteo air-quality response (recent history + forecast)."""
    return _get(AQ_URL, {
        "latitude": LAT, "longitude": LON,
        "hourly": AQ_VARS,
        "past_days": past_days, "forecast_days": forecast_days,
        "timezone": TZ,
    })


def fetch_weather(past_days=10, forecast_days=1):
    """Return the raw Open-Meteo weather response (recent history + forecast)."""
    return _get(WX_URL, {
        "latitude": LAT, "longitude": LON,
        "hourly": WX_VARS,
        "past_days": past_days, "forecast_days": forecast_days,
        "timezone": TZ,
    })
