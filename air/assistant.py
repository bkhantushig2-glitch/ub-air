"""Groq-powered AI layer for UB Air.

Two features, both grounded strictly in the live data the app already has:
  - summarize(): a short plain-English description of current conditions
  - ask():       answers a visitor's free-text question

This is an *additive* layer. If GROQ_API_KEY is not set, or Groq is unreachable,
every function returns None and the app renders normally without the AI features.
The rule-based advice in air/aqi.py stays the source of truth.

Uses the Groq OpenAI-compatible endpoint via `requests` - no extra dependency.
"""
import os

import requests

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = "llama-3.1-8b-instant"
TIMEOUT = 20

_SUMMARY_SYSTEM = (
    "You are the assistant for UB Air, an air-quality app for Ulaanbaatar. "
    "Write a friendly, plain-language summary of the current air in 2-3 short "
    "sentences for an ordinary person. Use only the data given to you - never "
    "invent numbers. Be concrete about what people should do. Do not use markdown."
)

_ASK_SYSTEM = (
    "You are the assistant for UB Air, an air-quality app for Ulaanbaatar. "
    "Answer the user's question using ONLY the air-quality data provided below. "
    "If the data does not cover the question, say so honestly. Guidelines: be "
    "specific and actionable; for moderate-or-worse air, name the at-risk groups "
    "(children, elderly, pregnant people, those with heart or lung conditions); "
    "anchor health judgements to the WHO guideline, not to what is 'normal for "
    "UB'; keep it to a short paragraph; do not use markdown."
)


def _api_key():
    return os.environ.get("GROQ_API_KEY")


def is_available():
    """True if a Groq API key is configured."""
    return bool(_api_key())


def _chat(system, user, temperature=0.4, max_tokens=350):
    key = _api_key()
    if not key:
        return None
    try:
        resp = requests.post(
            GROQ_URL, timeout=TIMEOUT,
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": os.environ.get("GROQ_MODEL", DEFAULT_MODEL),
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"].strip()
    except (requests.RequestException, KeyError, ValueError, IndexError):
        return None


def _format_context(snapshot, forecast, category, dust, advice):
    """Turn the app's live data into a plain-text block for the model to ground on."""
    lines = [
        f"Location: Ulaanbaatar. Reading time: {snapshot.get('time')} (local).",
        f"PM2.5: {snapshot.get('pm2_5')} ug/m3 - category: {category['label']}.",
        f"PM10: {snapshot.get('pm10')} ug/m3.",
        f"SO2: {snapshot.get('sulphur_dioxide')} ug/m3. "
        f"NO2: {snapshot.get('nitrogen_dioxide')} ug/m3. "
        f"CO: {snapshot.get('carbon_monoxide')} ug/m3. "
        f"Ozone: {snapshot.get('ozone')} ug/m3.",
        f"Dust: {snapshot.get('dust')} ug/m3. US AQI: {snapshot.get('us_aqi')}.",
        f"Temperature: {snapshot.get('temperature_2m')} C, "
        f"humidity {snapshot.get('relative_humidity_2m')}%, "
        f"wind {snapshot.get('wind_speed_10m')} km/h.",
        f"WHO 24-hour PM2.5 guideline is 15 ug/m3.",
        f"Dust-storm check: {dust['message']}",
    ]
    if forecast:
        lines.append(
            f"Forecast: PM2.5 in 24 hours is predicted to be about "
            f"{forecast['predicted_pm25']} ug/m3 (for {forecast['target_time']})."
        )
    if advice:
        lines.append("Rule-based advice already shown in the app: " + " ".join(advice))
    return "\n".join(lines)


def summarize(snapshot, forecast, category, dust, advice):
    """A short plain-English summary of current conditions, or None if unavailable."""
    context = _format_context(snapshot, forecast, category, dust, advice)
    return _chat(_SUMMARY_SYSTEM, "Current air-quality data:\n" + context,
                 temperature=0.5, max_tokens=200)


def ask(question, snapshot, forecast, category, dust, advice):
    """Answer a visitor's question grounded in current data, or None if unavailable."""
    context = _format_context(snapshot, forecast, category, dust, advice)
    user = f"Air-quality data:\n{context}\n\nUser question: {question}"
    return _chat(_ASK_SYSTEM, user, temperature=0.3, max_tokens=350)
