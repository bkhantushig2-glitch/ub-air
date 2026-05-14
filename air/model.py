"""Live inference: current conditions + the 24h-ahead PM2.5 forecast.

Ties together openmeteo (live data) + features (engineering) + the trained
Random Forest in model.joblib.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
from joblib import load

from . import openmeteo
from .features import FEATURE_COLS, engineer_features, merge_hourly

_MODEL_PATH = Path(__file__).parent.parent / "model.joblib"
_UB_TZ = timezone(timedelta(hours=8))  # Asia/Ulaanbaatar, GMT+8, no DST
_bundle = None


def _get_bundle():
    global _bundle
    if _bundle is None:
        if not _MODEL_PATH.exists():
            raise FileNotFoundError(
                "model.joblib not found - run `python3 train_model.py` first."
            )
        _bundle = load(_MODEL_PATH)
    return _bundle


def model_card():
    """Metrics + metadata for the /about page. Returns None if model is missing."""
    try:
        b = _get_bundle()
    except FileNotFoundError:
        return None
    return {
        "metrics": b["metrics"],
        "data_range": b["data_range"],
        "n_train_rows": b["n_train_rows"],
        "trained_at": b["trained_at"],
        "feature_count": len(b["feature_cols"]),
    }


def _now_ub():
    return datetime.now(_UB_TZ).replace(minute=0, second=0, microsecond=0, tzinfo=None)


def _load_live_df():
    """Fetch recent data, merge, engineer features. Returns (engineered_df, now_ts)."""
    aq = openmeteo.fetch_air_quality(past_days=10, forecast_days=1)
    wx = openmeteo.fetch_weather(past_days=10, forecast_days=1)
    merged = merge_hourly(aq["hourly"], wx["hourly"])
    df = engineer_features(merged)

    now = _now_ub()
    # latest available hour at or before "now" that has a real PM2.5 reading
    past = df[(df.index <= now) & df["pm2_5"].notna()]
    if past.empty:
        raise openmeteo.OpenMeteoError("No recent PM2.5 readings available")
    now_ts = past.index[-1]
    return df, now_ts


def current_snapshot(loaded=None):
    """Current conditions for the live dashboard."""
    df, now_ts = loaded if loaded is not None else _load_live_df()
    row = df.loc[now_ts]

    def val(col):
        v = row.get(col)
        return None if pd.isna(v) else round(float(v), 1)

    # last 48h of PM2.5 for the dashboard sparkline
    recent = df[df.index <= now_ts].tail(48)
    history = [
        {"time": t.strftime("%Y-%m-%d %H:%M"), "pm2_5": None if pd.isna(v) else round(float(v), 1)}
        for t, v in recent["pm2_5"].items()
    ]

    return {
        "time": now_ts.strftime("%Y-%m-%d %H:%M"),
        "pm2_5": val("pm2_5"),
        "pm10": val("pm10"),
        "sulphur_dioxide": val("sulphur_dioxide"),
        "nitrogen_dioxide": val("nitrogen_dioxide"),
        "carbon_monoxide": val("carbon_monoxide"),
        "ozone": val("ozone"),
        "dust": val("dust"),
        "us_aqi": val("us_aqi"),
        "temperature_2m": val("temperature_2m"),
        "relative_humidity_2m": val("relative_humidity_2m"),
        "wind_speed_10m": val("wind_speed_10m"),
        "history_48h": history,
    }


def predict_24h(loaded=None):
    """Run the Random Forest to forecast PM2.5 24 hours ahead."""
    bundle = _get_bundle()
    df, now_ts = loaded if loaded is not None else _load_live_df()

    feature_row = df.loc[[now_ts], bundle["feature_cols"]]
    # The pipeline's SimpleImputer handles any missing feature values.
    predicted = float(bundle["pipeline"].predict(feature_row)[0])
    predicted = max(0.0, round(predicted, 1))

    target_ts = now_ts + timedelta(hours=24)

    # recent actual PM2.5 (last 48h) for the chart
    recent = df[df.index <= now_ts].tail(48)
    actual_series = [
        {"time": t.strftime("%m-%d %H:%M"), "pm2_5": None if pd.isna(v) else round(float(v), 1)}
        for t, v in recent["pm2_5"].items()
    ]

    # Open-Meteo's own next-24h PM2.5 forecast, as a reference line
    future = df[(df.index > now_ts) & (df.index <= target_ts)]
    reference_series = [
        {"time": t.strftime("%m-%d %H:%M"), "pm2_5": None if pd.isna(v) else round(float(v), 1)}
        for t, v in future["pm2_5"].items()
    ]

    return {
        "predicted_pm25": predicted,
        "based_on_time": now_ts.strftime("%Y-%m-%d %H:%M"),
        "target_time": target_ts.strftime("%Y-%m-%d %H:%M"),
        "pm25_now": None if pd.isna(df.loc[now_ts, "pm2_5"]) else round(float(df.loc[now_ts, "pm2_5"]), 1),
        "actual_series": actual_series,
        "reference_series": reference_series,
    }


def live_overview():
    """Fetch once, return both the current snapshot and the 24h forecast.

    Used by the dashboard so a single page load makes one set of API calls.
    The forecast may be None if the model file is missing.
    """
    loaded = _load_live_df()
    snapshot = current_snapshot(loaded)
    try:
        forecast = predict_24h(loaded)
    except FileNotFoundError:
        forecast = None
    return snapshot, forecast
