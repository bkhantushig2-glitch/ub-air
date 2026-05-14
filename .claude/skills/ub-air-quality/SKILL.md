---
name: ub-air-quality
description: Domain expertise for the UB Air project — air-quality science, WHO and US AQI thresholds, Ulaanbaatar-specific pollution context, dust-storm detection, and the PM2.5 forecast model's feature design. Use when working on air-quality interpretation logic, health advice, dust detection, or the forecast model.
---

# UB Air Quality domain skill

This skill keeps air-quality logic in the UB Air project scientifically consistent.
Use it whenever editing `air/aqi.py`, `air/features.py`, `air/model.py`, or any
health-advice or category text.

## Pollutant reference

- **PM2.5** — fine particles < 2.5 µm. The headline pollutant in Ulaanbaatar; comes
  mostly from coal and raw-coal stoves in ger districts during the heating season.
  Penetrates deep into lungs. This is the model's forecast target.
- **PM10** — coarse particles < 10 µm. Includes road dust and wind-blown soil. A
  sharp PM10 rise *without* a matching PM2.5 rise signals a **dust event**.
- **SO₂** — sulphur dioxide. Strongly tied to coal burning, so it is a useful
  secondary UB signal.
- **NO₂, CO** — combustion gases (traffic, stoves).
- **O₃** — ground-level ozone; higher in sunny, warmer conditions.
- **Dust** — Open-Meteo's modelled dust concentration; rises during Gobi dust storms,
  most common in spring (Mar–May).

## PM2.5 health categories (US EPA breakpoints, µg/m³)

Use these exact bounds in `air/aqi.py`. They match Open-Meteo's `us_aqi`.

| Upper bound | Category | Colour |
|---|---|---|
| 12.0 | Good | #16a34a |
| 35.4 | Moderate | #eab308 |
| 55.4 | Unhealthy for Sensitive Groups | #f97316 |
| 150.4 | Unhealthy | #dc2626 |
| 250.4 | Very Unhealthy | #9333ea |
| ∞ | Hazardous | #7f1d1d |

The **WHO 2021 24-hour guideline is 15 µg/m³** — report values as a multiple of this
for public-health context (UB winter readings are routinely 5–15× over it).

## Ulaanbaatar-specific context

- **Heating season is Oct–Mar.** Treat these six months as the high-pollution regime
  (`is_heating_season` feature). Winter PM2.5 averages roughly 3× the summer level.
- **Temperature inversion** is the core local mechanism: cold surface air + a low
  atmospheric boundary layer traps stove smoke in the valley. The model approximates
  this with `inversion_proxy = boundary_layer_height * (temperature_2m + 30)`.
  Low values = strong inversion = pollution accumulates.
- **Diurnal pattern:** PM2.5 peaks in the evening and early morning (stoves burning,
  stable air), dips mid-afternoon.
- **Wind clears pollution; calm air lets it build.** Wind speed is a key feature.
- **Dust storms** are a separate spring problem — coarse-particle driven, so detect
  them via PM10 and the `dust` variable, not PM2.5.

## Dust-storm detection rule

Flag a likely dust event when **either**:
- PM10 > 75 µg/m³ **and** PM10 / PM2.5 ratio ≥ 2.5 (coarse-particle signature), or
- modelled `dust` > 200 µg/m³.

Keep this logic in `dust_storm_status()`. Do not trigger dust warnings off PM2.5.

## Health advice principles

- Advice must be **specific and actionable** ("wear an N95 outside", "keep windows
  closed"), not vague ("be careful").
- Always name the at-risk groups for Moderate+ levels: children, elderly, pregnant
  people, and those with heart or lung conditions.
- When a forecast is available, compare tomorrow to today and tell the user whether
  to expect improvement or worsening.
- Never imply a reading is safe just because it is "normal for UB" — anchor to the
  WHO guideline.

## Forecast model notes

- Target: PM2.5 **24 hours ahead**, hourly.
- The model is a Random Forest trained on ~32k hours of Open-Meteo data
  (Sept 2022 – Apr 2026).
- Features: PM2.5 lags (1–168 h), rolling means/std, weather variables, cyclic
  calendar encodings, and the inversion proxy. The full list is `FEATURE_COLS` in
  `air/features.py` — training and live inference must use the **same** list in the
  **same order**.
- The honest baseline to beat is **persistence** (tomorrow = today). UB PM2.5 is
  highly autocorrelated, so persistence is already decent; the model's value shows up
  most during winter inversion episodes.
