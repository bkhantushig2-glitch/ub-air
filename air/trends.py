"""Historical trend aggregates from the cached 3.5-year UB dataset.

Computed once and cached in memory - this is the EDA from the Modern Topics
notebook, turned into chart-ready data for the /trends page.
"""
from pathlib import Path

from .features import load_raw_from_files

_DATA = Path(__file__).parent.parent / "data"
_cache = None

_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
           "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def get_trends():
    """Return chart-ready historical aggregates (cached after first call)."""
    global _cache
    if _cache is not None:
        return _cache

    raw = load_raw_from_files(_DATA / "air_quality_ub.json", _DATA / "weather_ub.json")
    df = raw.set_index("time")
    df["month"] = df.index.month
    df["hour"] = df.index.hour
    df["is_heating"] = df["month"].isin([10, 11, 12, 1, 2, 3])

    # Daily mean PM2.5 time series
    daily = df["pm2_5"].resample("D").mean().dropna()
    daily_series = [
        {"date": d.strftime("%Y-%m-%d"), "pm2_5": round(float(v), 1)}
        for d, v in daily.items()
    ]

    # Monthly average PM2.5
    monthly = df.groupby("month")["pm2_5"].mean()
    monthly_series = [
        {"month": _MONTHS[m - 1], "pm2_5": round(float(monthly[m]), 1)}
        for m in range(1, 13) if m in monthly.index
    ]

    # Diurnal cycle during heating season (Oct-Mar)
    diurnal = df[df["is_heating"]].groupby("hour")["pm2_5"].mean()
    diurnal_series = [
        {"hour": int(h), "pm2_5": round(float(diurnal[h]), 1)}
        for h in range(24) if h in diurnal.index
    ]

    # Heating vs non-heating summary
    season = df.groupby("is_heating")["pm2_5"].agg(["mean", "median", "max"])
    seasons = {
        "heating": {
            "label": "Heating season (Oct-Mar)",
            "mean": round(float(season.loc[True, "mean"]), 1),
            "median": round(float(season.loc[True, "median"]), 1),
            "max": round(float(season.loc[True, "max"]), 1),
        },
        "non_heating": {
            "label": "Non-heating season (Apr-Sep)",
            "mean": round(float(season.loc[False, "mean"]), 1),
            "median": round(float(season.loc[False, "median"]), 1),
            "max": round(float(season.loc[False, "max"]), 1),
        },
    }

    _cache = {
        "daily": daily_series,
        "monthly": monthly_series,
        "diurnal": diurnal_series,
        "seasons": seasons,
        "date_range": [daily_series[0]["date"], daily_series[-1]["date"]],
        "total_hours": int(len(df)),
    }
    return _cache
