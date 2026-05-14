"""Feature engineering for the UB PM2.5 forecast model.

Lifted from the Modern Topics Assignment 7 notebook so the web app builds the
exact same features the model was trained on. Used by both train_model.py
(historical data) and air/model.py (live data).
"""
import json

import numpy as np
import pandas as pd

# The columns the Random Forest is trained on. Order matters: the live feature
# row must match this exactly.
FEATURE_COLS = [
    "pm2_5", "pm10",
    "pm25_lag1h", "pm25_lag3h", "pm25_lag6h", "pm25_lag12h",
    "pm25_lag24h", "pm25_lag48h", "pm25_lag72h", "pm25_lag168h",
    "pm25_rolling24h_mean", "pm25_rolling24h_std", "pm25_rolling72h_mean",
    "temperature_2m", "relative_humidity_2m", "wind_speed_10m",
    "wind_dir_sin", "wind_dir_cos",
    "surface_pressure", "boundary_layer_height", "precipitation",
    "inversion_proxy",
    "hour_sin", "hour_cos", "month_sin", "month_cos",
    "dayofweek", "is_heating_season",
]

LAGS = [1, 3, 6, 12, 24, 48, 72, 168]


def merge_hourly(aq_hourly, wx_hourly):
    """Merge an air-quality hourly block and a weather hourly block on timestamp.

    Each block is the `hourly` dict from an Open-Meteo JSON response.
    """
    aq_df = pd.DataFrame(aq_hourly)
    wx_df = pd.DataFrame(wx_hourly)
    aq_df["time"] = pd.to_datetime(aq_df["time"])
    wx_df["time"] = pd.to_datetime(wx_df["time"])
    merged = aq_df.merge(wx_df, on="time", how="inner")
    return merged.sort_values("time").reset_index(drop=True)


def load_raw_from_files(aq_path, wx_path):
    """Load the two cached Open-Meteo JSON files into one merged dataframe."""
    with open(aq_path) as f:
        aq = json.load(f)
    with open(wx_path) as f:
        wx = json.load(f)
    return merge_hourly(aq["hourly"], wx["hourly"])


def engineer_features(raw):
    """Add all model features to a merged raw dataframe (indexed by time).

    Does NOT drop rows or add the target — callers decide that.
    """
    df = raw.copy()
    df = df.set_index("time").asfreq("h")
    df = df.ffill(limit=6).bfill(limit=6)

    df["hour"] = df.index.hour
    df["dayofweek"] = df.index.dayofweek
    df["month"] = df.index.month
    df["is_heating_season"] = df["month"].isin([10, 11, 12, 1, 2, 3]).astype(int)

    df["hour_sin"] = np.sin(2 * np.pi * df["hour"] / 24)
    df["hour_cos"] = np.cos(2 * np.pi * df["hour"] / 24)
    df["month_sin"] = np.sin(2 * np.pi * df["month"] / 12)
    df["month_cos"] = np.cos(2 * np.pi * df["month"] / 12)

    df["wind_dir_sin"] = np.sin(np.deg2rad(df["wind_direction_10m"]))
    df["wind_dir_cos"] = np.cos(np.deg2rad(df["wind_direction_10m"]))

    # Inversion proxy: low boundary layer + cold surface traps pollution.
    df["inversion_proxy"] = df["boundary_layer_height"].ffill() * (df["temperature_2m"] + 30)

    for lag in LAGS:
        df[f"pm25_lag{lag}h"] = df["pm2_5"].shift(lag)

    df["pm25_rolling24h_mean"] = df["pm2_5"].shift(1).rolling(24).mean()
    df["pm25_rolling24h_std"] = df["pm2_5"].shift(1).rolling(24).std()
    df["pm25_rolling72h_mean"] = df["pm2_5"].shift(1).rolling(72).mean()

    return df
