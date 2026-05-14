"""Train the 24h-ahead PM2.5 forecast model and save it to model.joblib.

Replicates the modelling from the Modern Topics Assignment 7 notebook:
load the cached Open-Meteo data, engineer features, train a Random Forest,
evaluate on a time-based hold-out, then retrain on all data for production.

Run once:  python3 train_model.py
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import dump
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from air.features import FEATURE_COLS, engineer_features, load_raw_from_files

RANDOM_STATE = 42
HERE = Path(__file__).parent
DATA = HERE / "data"


def build_pipeline():
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
        ("model", RandomForestRegressor(
            n_estimators=200, min_samples_leaf=8, max_features="sqrt",
            random_state=RANDOM_STATE, n_jobs=-1,
        )),
    ])


def main():
    print("Loading cached Open-Meteo data...")
    raw = load_raw_from_files(DATA / "air_quality_ub.json", DATA / "weather_ub.json")
    print(f"  merged hourly rows: {len(raw):,}")

    df = engineer_features(raw)
    df["target_pm25"] = df["pm2_5"].shift(-24)
    modeling = df.dropna(subset=["target_pm25", "pm25_lag168h", "pm25_rolling72h_mean"]).copy()
    print(f"  rows after feature engineering: {len(modeling):,}")

    X = modeling[FEATURE_COLS]
    y = modeling["target_pm25"]

    # Time-based split: most recent winter is the test set (no future leakage).
    n = len(modeling)
    train_end = int(n * 0.85)
    X_train, y_train = X.iloc[:train_end], y.iloc[:train_end]
    X_test, y_test = X.iloc[train_end:], y.iloc[train_end:]

    print("Evaluating on held-out test set...")
    pipe = build_pipeline()
    pipe.fit(X_train, y_train)
    pred = pipe.predict(X_test)
    persistence = X_test["pm2_5"].values

    metrics = {
        "rmse": float(np.sqrt(mean_squared_error(y_test, pred))),
        "mae": float(mean_absolute_error(y_test, pred)),
        "r2": float(r2_score(y_test, pred)),
        "persistence_rmse": float(np.sqrt(mean_squared_error(y_test, persistence))),
        "n_test": int(len(y_test)),
    }
    improvement = (1 - metrics["rmse"] / metrics["persistence_rmse"]) * 100
    print(f"  Random Forest  RMSE={metrics['rmse']:.2f}  MAE={metrics['mae']:.2f}  R2={metrics['r2']:.3f}")
    print(f"  Persistence    RMSE={metrics['persistence_rmse']:.2f}")
    print(f"  Improvement over persistence: {improvement:.1f}%")

    print("Retraining on all data for production...")
    final_pipe = build_pipeline()
    final_pipe.fit(X, y)

    bundle = {
        "pipeline": final_pipe,
        "feature_cols": FEATURE_COLS,
        "metrics": metrics,
        "data_range": [str(modeling.index.min()), str(modeling.index.max())],
        "n_train_rows": int(n),
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    out = HERE / "model.joblib"
    dump(bundle, out, compress=3)
    print(f"Saved {out} ({out.stat().st_size / 1e6:.1f} MB)")

    # Also drop a small JSON model card for the /about page and README.
    card = {k: bundle[k] for k in ("metrics", "data_range", "n_train_rows", "trained_at")}
    (HERE / "model_card.json").write_text(json.dumps(card, indent=2))
    print("Saved model_card.json")


if __name__ == "__main__":
    main()
