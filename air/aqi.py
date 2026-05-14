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


# Plain-language info + good/moderate/high bands for each dashboard metric.
# bands: list of (upper_bound, label, color); the last bound is float("inf").
# A `bands` of None means the metric has no health scale (e.g. temperature).
_GREEN, _YELLOW, _ORANGE, _RED, _PURPLE = "#16a34a", "#eab308", "#f97316", "#dc2626", "#9333ea"

POLLUTANT_INFO = {
    "pm2_5": {
        "name": "PM2.5",
        "what": "Tiny particles from smoke and burning - small enough to reach deep "
                "into your lungs. The main health risk in UB's winter air.",
        "bands": [(12.0, "Good", _GREEN), (35.4, "Moderate", _YELLOW),
                  (55.4, "High", _ORANGE), (150.4, "Very High", _RED),
                  (float("inf"), "Hazardous", _PURPLE)],
    },
    "pm10": {
        "name": "PM10",
        "what": "Larger dust and soil particles. A jump here without a PM2.5 jump "
                "usually means a dust storm, not smoke.",
        "bands": [(50, "Good", _GREEN), (100, "Moderate", _YELLOW),
                  (150, "High", _ORANGE), (float("inf"), "Very High", _RED)],
    },
    "us_aqi": {
        "name": "US AQI",
        "what": "A single 0-500 score that combines all pollutants into one number. "
                "Under 50 is good; over 150 is unhealthy for everyone.",
        "bands": [(50, "Good", _GREEN), (100, "Moderate", _YELLOW),
                  (150, "Unhealthy (sensitive)", _ORANGE), (200, "Unhealthy", _RED),
                  (300, "Very Unhealthy", _PURPLE), (float("inf"), "Hazardous", "#7f1d1d")],
    },
    "sulphur_dioxide": {
        "name": "SO₂",
        "what": "Sulphur dioxide - a gas released by burning coal. High levels mean "
                "a lot of stove and power-plant smoke is in the air.",
        "bands": [(40, "Good", _GREEN), (125, "Moderate", _YELLOW),
                  (350, "High", _ORANGE), (float("inf"), "Very High", _RED)],
    },
    "nitrogen_dioxide": {
        "name": "NO₂",
        "what": "Nitrogen dioxide - comes mostly from traffic and combustion. "
                "Irritates the airways at high levels.",
        "bands": [(25, "Good", _GREEN), (100, "Moderate", _YELLOW),
                  (200, "High", _ORANGE), (float("inf"), "Very High", _RED)],
    },
    "carbon_monoxide": {
        "name": "CO",
        "what": "Carbon monoxide - an invisible gas from incomplete burning. "
                "Outdoor levels are usually well below harmful amounts.",
        "bands": [(4000, "Good", _GREEN), (10000, "Moderate", _YELLOW),
                  (30000, "High", _ORANGE), (float("inf"), "Very High", _RED)],
    },
    "ozone": {
        "name": "Ozone",
        "what": "Ground-level ozone - forms in sunlight and can irritate the lungs. "
                "Tends to be higher on warm, sunny afternoons.",
        "bands": [(100, "Good", _GREEN), (160, "Moderate", _YELLOW),
                  (240, "High", _ORANGE), (float("inf"), "Very High", _RED)],
    },
    "dust": {
        "name": "Dust",
        "what": "Modelled dust concentration. Rises during Gobi dust storms, which "
                "are most common in spring.",
        "bands": [(50, "Low", _GREEN), (200, "Moderate", _YELLOW),
                  (500, "High", _ORANGE), (float("inf"), "Very High", _RED)],
    },
    "temperature_2m": {
        "name": "Temperature",
        "what": "Air temperature. It matters here because cold, calm air traps stove "
                "smoke close to the ground - the winter inversion effect.",
        "bands": None,
    },
}


def pollutant_status(key, value):
    """Return {label, color} for a pollutant value, or None if it has no scale."""
    info = POLLUTANT_INFO.get(key)
    if info is None or info["bands"] is None or value is None:
        return None
    for upper, label, color in info["bands"]:
        if value <= upper:
            return {"label": label, "color": color}
    return None


def headline(pm25, category):
    """One plain-language sentence describing the current air for any visitor."""
    if pm25 is None:
        return "We don't have a current air-quality reading for Ulaanbaatar right now."
    label = category["label"].lower()
    lead = f"Ulaanbaatar's air is {label} right now ({pm25:.0f} µg/m³ of PM2.5)"
    tails = {
        "good": " - a healthy day to be outside.",
        "moderate": " - fine for most people, but very sensitive groups should pay attention.",
        "unhealthy for sensitive groups": " - children, the elderly, and people with "
            "heart or lung conditions should limit time outdoors.",
        "unhealthy": " - everyone should cut back on outdoor activity and wear a mask outside.",
        "very unhealthy": " - avoid going outside and keep windows closed.",
        "hazardous": " - a health emergency; stay indoors with air filtration running.",
    }
    return lead + tails.get(label, ".")


def scale_position(pm25):
    """Position (0-100%) of a PM2.5 value along a Good->Hazardous visual scale.

    The scale is capped at 250 ug/m3 (top of 'Very Unhealthy') so the marker
    stays on the bar during extreme readings.
    """
    if pm25 is None:
        return None
    return round(min(pm25, 250) / 250 * 100, 1)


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
