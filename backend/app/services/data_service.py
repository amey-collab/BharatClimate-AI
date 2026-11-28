"""
data_service.py — Fast runtime data layer.

Never loads the raw XLSX. Uses only:
  - backend/data/stations_history.csv  (pre-processed, ~90 rows/station)

The XLSX is only used offline for model training.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
HISTORY_CSV = ROOT / "backend" / "data" / "stations_history.csv"

# Column name constants
TEMP_COL      = "avg_temp"
MIN_TEMP_COL  = "min_temp"
MAX_TEMP_COL  = "max_temp"
RAIN_COL      = "rainfall"
WIND_COL      = "wind_speed"
PRESSURE_COL  = "air_pressure"
ELEVATION_COL = "elevation"
LAT_COL       = "latitude"
LON_COL       = "longitude"

FEATURES = [TEMP_COL, MIN_TEMP_COL, MAX_TEMP_COL, RAIN_COL, WIND_COL, PRESSURE_COL, ELEVATION_COL]

# Cached DataFrames
_df_cache: pd.DataFrame | None = None


def _invalidate_cache():
    global _df_cache
    _df_cache = None


def _load_csv() -> pd.DataFrame:
    global _df_cache
    if _df_cache is not None:
        return _df_cache

    if not HISTORY_CSV.exists():
        raise FileNotFoundError(
            f"stations_history.csv not found at {HISTORY_CSV}. "
            "Run backend/scripts/preprocess_dataset.py first."
        )

    df = pd.read_csv(HISTORY_CSV, parse_dates=["date_of_record"])
    for col in [TEMP_COL, MIN_TEMP_COL, MAX_TEMP_COL, RAIN_COL, WIND_COL, PRESSURE_COL, ELEVATION_COL, LAT_COL, LON_COL]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["date_of_record", "station_name", LAT_COL, LON_COL])
    df = df.sort_values(["station_name", "date_of_record"]).reset_index(drop=True)
    _df_cache = df
    return _df_cache


def get_dataframe() -> pd.DataFrame:
    """Full history CSV (used by ML forecasting)."""
    return _load_csv()


def get_clean_dataframe() -> pd.DataFrame:
    """Alias for compatibility."""
    return _load_csv()


def get_all_stations() -> List[str]:
    return sorted(_load_csv()["station_name"].unique().tolist())


def get_all_states() -> List[str]:
    return sorted(_load_csv()["state"].dropna().unique().tolist())


def get_city_records(city: str) -> pd.DataFrame:
    df = _load_csv()
    return df[df["station_name"].str.lower() == city.lower()].reset_index(drop=True)


def get_latest_record(city: str) -> Dict:
    records = get_city_records(city)
    if records.empty:
        return {}
    row = records.iloc[-1].to_dict()
    return _serialize(row)


# ── Risk engine ──────────────────────────────────────────────────────────────

def _risk_score(temp: float, rain: float, wind: float, pressure: float) -> float:
    """
    Composite risk score 0–100.
    Calibrated for India's full annual range so score is meaningful year-round:
      temp:     0°C → 0pts, 15°C → 25pts, 30°C → 65pts, 40°C → 90pts, 45°C → 100pts
      rain:     0mm → 0,  10mm → 15,  30mm → 40,  60mm → 70, 100mm → 100
      wind:     anything above 10 km/h starts contributing
      pressure: deviation from 1013 hPa
    """
    import math

    # Temperature score — piecewise so winter temps still vary meaningfully
    if temp <= 0:
        t = max(0.0, 10 - abs(temp) * 0.5)   # cold-stress adds a little
    elif temp <= 15:
        t = (temp / 15) * 25                   # 0–25 pts
    elif temp <= 30:
        t = 25 + ((temp - 15) / 15) * 40      # 25–65 pts
    elif temp <= 40:
        t = 65 + ((temp - 30) / 10) * 25      # 65–90 pts
    else:
        t = min(100, 90 + (temp - 40) * 2)    # 90–100 pts

    # Rainfall score — logarithmic so small amounts still show
    if rain <= 0:
        r = 0.0
    elif rain <= 5:
        r = (rain / 5) * 12
    elif rain <= 20:
        r = 12 + ((rain - 5) / 15) * 20
    elif rain <= 60:
        r = 32 + ((rain - 20) / 40) * 35
    else:
        r = min(100, 67 + ((rain - 60) / 40) * 33)

    # Wind score — above 10 km/h
    if wind > 10:
        w = min(100, ((wind - 10) / 30) * 100)
    else:
        w = 0.0

    # Pressure anomaly score
    dev = abs(pressure - 1013.0) if pressure else 0
    p = min(100, (dev / 20) * 100)

    score = 0.50 * t + 0.30 * r + 0.12 * w + 0.08 * p
    return round(min(100.0, max(0.0, score)), 2)


def _risk_category(score: float) -> str:
    # Tighter bands so real variation is visible in winter data
    if score < 20:
        return "Low"
    if score < 45:
        return "Medium"
    return "High"


def _risk_color(score: float) -> str:
    if score < 20:
        return "#22c55e"
    if score < 45:
        return "#facc15"
    return "#ef4444"


def _risk_explanation(temp: float, rain: float, wind: float, pressure: float) -> List[str]:
    reasons = []
    if temp >= 38:
        reasons.append(f"Extreme heat: {temp:.1f}°C")
    elif temp >= 30:
        reasons.append(f"High temperature: {temp:.1f}°C")
    elif temp <= 5:
        reasons.append(f"Cold stress: {temp:.1f}°C")
    if rain >= 30:
        reasons.append(f"Heavy rainfall: {rain:.1f} mm")
    elif rain >= 10:
        reasons.append(f"Moderate rainfall: {rain:.1f} mm")
    if wind >= 20:
        reasons.append(f"Strong winds: {wind:.1f} km/h")
    elif wind >= 12:
        reasons.append(f"Elevated winds: {wind:.1f} km/h")
    if pressure and abs(pressure - 1013) > 12:
        reasons.append(f"Pressure anomaly: {pressure:.0f} hPa ({pressure-1013:+.0f})")
    if not reasons:
        reasons.append("Conditions within normal seasonal range")
    return reasons


# ── Serializers ───────────────────────────────────────────────────────────────

def _safe(val, default=0.0) -> float:
    """Return a finite float, replacing NaN/None/Inf with default."""
    import math
    try:
        v = float(val)
        return default if (math.isnan(v) or math.isinf(v)) else v
    except (TypeError, ValueError):
        return default


def _serialize(row: Dict) -> Dict:
    temp     = _safe(row.get(TEMP_COL),     0.0)
    rain     = _safe(row.get(RAIN_COL),     0.0)
    wind     = _safe(row.get(WIND_COL),     0.0)
    pressure = _safe(row.get(PRESSURE_COL), 1013.0)
    lat      = _safe(row.get(LAT_COL),      0.0)
    lon      = _safe(row.get(LON_COL),      0.0)
    score    = _risk_score(temp, rain, wind, pressure)

    return {
        "station_name": row.get("station_name"),
        "state":        row.get("state"),
        "district":     row.get("district"),
        "latitude":     round(lat, 6),
        "longitude":    round(lon, 6),
        "lat":          round(lat, 6),
        "lon":          round(lon, 6),
        "temperature":  round(temp, 2),
        "rainfall":     round(rain, 2),
        "wind_speed":   round(wind, 2),
        "pressure":     round(pressure, 2),
        "elevation":    round(float(row.get(ELEVATION_COL) or 0), 1),
        "risk_score":   score,
        "risk_category": _risk_category(score),
        "risk_color":    _risk_color(score),
        "risk_explanation": _risk_explanation(temp, rain, wind, pressure),
        "date":         str(row.get("date_of_record", ""))[:10],
    }


def get_all_cities() -> List[Dict]:
    df = _load_csv()
    latest = (
        df.sort_values(["station_name", "date_of_record"])
        .groupby("station_name")
        .tail(1)
        .reset_index(drop=True)
    )
    return [_serialize(r.to_dict()) for _, r in latest.iterrows()]


# ── Dashboard / Analytics ─────────────────────────────────────────────────────

def compute_risk_score(record: Dict) -> float:
    return _risk_score(
        float(record.get("temperature") or 0),
        float(record.get("rainfall") or 0),
        float(record.get("wind_speed") or 0),
        float(record.get("pressure") or 1013),
    )


def categorize_risk(score: float) -> str:
    return _risk_category(score)


def explain_risk(record: Dict) -> List[str]:
    return _risk_explanation(
        float(record.get("temperature") or 0),
        float(record.get("rainfall") or 0),
        float(record.get("wind_speed") or 0),
        float(record.get("pressure") or 1013),
    )


def enrich_forecast_record(city: str, forecast: Dict, day: int) -> Dict:
    latest = get_latest_record(city)
    temp     = round(_safe(forecast.get("temperature"),   0.0), 2)
    rain     = round(_safe(forecast.get("rainfall"),      0.0), 2)
    wind     = round(_safe(latest.get("wind_speed"),      0.0), 2)
    pressure = round(_safe(latest.get("pressure"),     1013.0), 2)
    score    = _risk_score(temp, rain, wind, pressure)

    return {
        **latest,
        "day":               day,
        "forecast_day":      day,
        "temperature":       temp,
        "rainfall":          rain,
        "temperature_lower": round(float(forecast.get("temperature_lower", temp)), 2),
        "temperature_upper": round(float(forecast.get("temperature_upper", temp)), 2),
        "rainfall_lower":    round(max(0.0, float(forecast.get("rainfall_lower", rain))), 2),
        "rainfall_upper":    round(float(forecast.get("rainfall_upper", rain)), 2),
        "confidence":        round(float(forecast.get("confidence", 0.75)), 2),
        "wind_speed":        wind,
        "pressure":          pressure,
        "risk_score":        score,
        "risk_category":     _risk_category(score),
        "risk_color":        _risk_color(score),
        "risk_explanation":  _risk_explanation(temp, rain, wind, pressure),
    }


def get_dashboard_summary() -> Dict:
    cities = get_all_cities()
    if not cities:
        return {}

    def _safe_avg(key):
        vals = [c[key] for c in cities if c.get(key) is not None and not (isinstance(c[key], float) and c[key] != c[key])]
        return round(sum(vals) / len(vals), 2) if vals else 0.0

    avg_temp     = _safe_avg("temperature")
    avg_rain     = _safe_avg("rainfall")
    avg_pressure = _safe_avg("pressure")
    avg_wind     = _safe_avg("wind_speed")
    high_risk    = sum(1 for c in cities if c["risk_category"] == "High")

    from ..database import SessionLocal
    from ..models import AlertRecord
    db = SessionLocal()
    try:
        total_alerts = db.query(AlertRecord).count()
    finally:
        db.close()

    return {
        "total_stations":     len(cities),
        "average_temperature": avg_temp,
        "average_rainfall":   avg_rain,
        "average_pressure":   avg_pressure,
        "average_wind_speed": avg_wind,
        "high_risk_cities":  high_risk,
        "total_alerts":      total_alerts,
    }


def get_analytics() -> Dict:
    cities = get_all_cities()
    hottest = sorted(cities, key=lambda c: c["temperature"], reverse=True)[:10]
    wettest  = sorted(cities, key=lambda c: c["rainfall"],    reverse=True)[:10]
    riskiest = sorted(cities, key=lambda c: c["risk_score"],  reverse=True)[:10]

    # State-level rollup
    state_map: Dict[str, list] = {}
    for c in cities:
        state_map.setdefault(c["state"], []).append(c)

    state_summary = []
    for state, rows in sorted(state_map.items()):
        state_summary.append({
            "state":    state,
            "avg_temp": round(sum(r["temperature"] for r in rows) / len(rows), 2),
            "avg_rain": round(sum(r["rainfall"]    for r in rows) / len(rows), 2),
            "risk_score": round(sum(r["risk_score"] for r in rows) / len(rows), 2),
            "risk_category": _risk_category(sum(r["risk_score"] for r in rows) / len(rows)),
            "station_count": len(rows),
        })

    return {
        "top_hottest_cities":   hottest,
        "top_rainfall_cities":  wettest,
        "highest_risk_cities":  riskiest,
        "state_summary":        state_summary,
    }


def build_alerts() -> List[Dict]:
    alerts = []
    for city in get_all_cities():
        name  = city["station_name"]
        state = city["state"]
        temp  = city["temperature"]
        rain  = city["rainfall"]
        wind  = city["wind_speed"]
        press = city["pressure"]

        if temp > 40:
            alerts.append({
                "city": name, "state": state,
                "alert_type": "Heatwave", "severity": "Critical",
                "probability": 0.85, "impact_level": "Severe",
                "forecast_day": 1, "value": round(temp, 2),
                "message": f"Heatwave: {temp:.1f}°C exceeds 40°C threshold.",
            })
        if rain > 50:
            alerts.append({
                "city": name, "state": state,
                "alert_type": "Heavy Rain", "severity": "High",
                "probability": 0.78, "impact_level": "High",
                "forecast_day": 1, "value": round(rain, 2),
                "message": f"Heavy Rain: {rain:.1f} mm in latest record.",
            })
        if abs(press - 1000) > 15 and wind > 10:
            alerts.append({
                "city": name, "state": state,
                "alert_type": "Extreme Weather", "severity": "High",
                "probability": 0.70, "impact_level": "High",
                "forecast_day": 1, "value": round(abs(press - 1000) + wind, 2),
                "message": f"Pressure anomaly {abs(press-1000):.1f} hPa with elevated winds {wind:.1f} km/h.",
            })
    return alerts


# Compat stubs
def ensure_city_coordinates() -> None:
    return

def serialize_climate_record(row: Dict) -> Dict:
    return _serialize(row)

def serialize_dataset_record(row: Dict) -> Dict:
    return _serialize(row)
