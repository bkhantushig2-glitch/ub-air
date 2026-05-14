"""Air-quality interpretation: health categories, dust-storm detection, advice.

PM2.5 categories use the US EPA breakpoints (widely used and what Open-Meteo's
us_aqi follows). The WHO 2021 24-hour guideline is 15 ug/m3 - shown for reference.
"""

WHO_24H_GUIDELINE = 15  # ug/m3

# (upper bound ug/m3, label, color hex, short advice)
PM25_BANDS = [
    (12.0, "Good", "#16a34a", "Air quality is healthy. Enjoy outdoor activity."),
    (35.4, "Moderate", "#eab308", "Acceptable. Unusually sensitive people should watch for symptoms."),
    (55.4, "Unhealthy for Sensitive Groups", "#f97316",
     "Children, elderly, and people with heart or lung conditions should limit time outside."),
    (150.4, "Unhealthy", "#dc2626",
     "Everyone should reduce time outdoors. Wear a mask outside and run an air purifier."),
    (250.4, "Very Unhealthy", "#9333ea",
     "Avoid outdoor activity. Keep windows closed. Masks (N95/KN95) strongly advised."),
    (float("inf"), "Hazardous", "#7f1d1d",
     "Health emergency. Stay indoors with windows sealed and air filtration running."),
]


def pm25_category(value):
    """Return {label, color, advice, who_ratio} for a PM2.5 value in ug/m3."""
    if value is None:
        return {"label": "Unknown", "color": "#6b7280",
                "advice": "No reading available right now.", "who_ratio": None}
    for upper, label, color, advice in PM25_BANDS:
        if value <= upper:
            return {"label": label, "color": color, "advice": advice,
                    "who_ratio": round(value / WHO_24H_GUIDELINE, 1)}
    # unreachable - last band is inf
    return {"label": "Hazardous", "color": "#7f1d1d", "advice": "", "who_ratio": None}


def us_aqi_category(aqi):
    """Coarse label for an Open-Meteo us_aqi value."""
    if aqi is None:
        return "Unknown"
    bands = [(50, "Good"), (100, "Moderate"), (150, "Unhealthy for Sensitive Groups"),
             (200, "Unhealthy"), (300, "Very Unhealthy"), (float("inf"), "Hazardous")]
    for upper, label in bands:
        if aqi <= upper:
            return label
    return "Hazardous"


def dust_storm_status(pm10, pm2_5, dust):
    """Detect a likely Gobi dust event.

    Dust storms push PM10 up far more than PM2.5 (coarse particles), and
    Open-Meteo's `dust` variable rises directly. We flag when either signal
    is clearly elevated.
    """
    reasons = []
    ratio = None
    if pm10 and pm2_5 and pm2_5 > 0:
        ratio = round(pm10 / pm2_5, 1)
        if pm10 > 75 and ratio >= 2.5:
            reasons.append(f"PM10 is {pm10:.0f} ug/m3, {ratio}x the PM2.5 level (coarse-dust signature)")
    if dust is not None and dust > 200:
        reasons.append(f"Modelled dust concentration is high ({dust:.0f} ug/m3)")

    return {
        "active": bool(reasons),
        "ratio": ratio,
        "message": ("Likely dust event in progress. " + " ".join(reasons))
        if reasons else "No dust event detected.",
    }


def health_advice(pm25_now, pm25_forecast):
    """Plain-language 'what should I do' guidance from now + tomorrow's PM2.5."""
    now = pm25_category(pm25_now)
    items = [now["advice"]]
    if pm25_forecast is not None:
        fc = pm25_category(pm25_forecast)
        if pm25_now is not None and pm25_forecast > pm25_now * 1.3:
            items.append(f"Air is forecast to get worse tomorrow (~{pm25_forecast:.0f} ug/m3, "
                         f"{fc['label']}). Plan indoor activities and prepare masks.")
        elif pm25_now is not None and pm25_forecast < pm25_now * 0.7:
            items.append(f"Air should improve tomorrow (~{pm25_forecast:.0f} ug/m3, {fc['label']}).")
        else:
            items.append(f"Tomorrow looks similar (~{pm25_forecast:.0f} ug/m3, {fc['label']}).")
    return items
