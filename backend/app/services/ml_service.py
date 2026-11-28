"""
ml_service.py — LSTM forecast engine.

Uses pre-trained models (models/*.keras) + feature_scaler.pkl.
Never retrains at runtime. The XLSX is only used offline via train_offline.py.
"""
from __future__ import annotations

import json
import pickle
import time
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.preprocessing import MinMaxScaler

from .data_service import (
    TEMP_COL, MIN_TEMP_COL, MAX_TEMP_COL,
    RAIN_COL, WIND_COL, PRESSURE_COL, ELEVATION_COL,
    enrich_forecast_record,
    get_all_cities,
    get_city_records,
)

ROOT      = Path(__file__).resolve().parents[3]
MODEL_DIR = ROOT / "models"

TEMP_MODEL_PATH = MODEL_DIR / "temperature_model.keras"
RAIN_MODEL_PATH = MODEL_DIR / "rainfall_model.keras"
SCALER_PATH     = MODEL_DIR / "feature_scaler.pkl"
METRICS_PATH    = MODEL_DIR / "model_metrics.json"

SEQUENCE_LEN = 30
FORECAST_CACHE_TTL = 60 * 30  # 30 minutes

TEMPERATURE_BASE_FEATURES = ["avg_temp", "min_temp", "max_temp", "rainfall", "wind_speed", "air_pressure", "elevation"]
RAIN_BASE_FEATURES        = ["rainfall", "avg_temp", "wind_speed", "air_pressure", "elevation"]

ENGINEERED_FEATURES = [
    "day_sin", "day_cos", "month_sin", "month_cos",
    "temp_7d_mean", "rain_7d_mean", "temp_lag_1", "rain_lag_1",
]

TEMPERATURE_MODEL_FEATURES = [*TEMPERATURE_BASE_FEATURES, *ENGINEERED_FEATURES]
RAIN_MODEL_FEATURES        = [*RAIN_BASE_FEATURES,        *ENGINEERED_FEATURES]

# In-process caches
_FORECAST_CACHE:  Dict[Tuple[str, int], Tuple[float, List[Dict]]] = {}
_ALL_CITY_CACHE:  Dict[Tuple[int, int], Tuple[float, List[Dict]]] = {}
_MODEL_CACHE:     Dict[str, object] = {"temp": None, "rain": None}

# ── TensorFlow lazy import ────────────────────────────────────────────────────
try:
    import tensorflow as tf
    from tensorflow.keras.models import load_model as _keras_load
    _TF_OK = True
except Exception:
    tf = None
    _keras_load = None
    _TF_OK = False


def _tf_available() -> bool:
    return _TF_OK and _keras_load is not None


# ── Scaler / model loaders ───────────────────────────────────────────────────

def _load_scaler() -> Tuple[MinMaxScaler, MinMaxScaler]:
    if not SCALER_PATH.exists():
        raise FileNotFoundError("feature_scaler.pkl not found. Train models first.")
    with open(SCALER_PATH, "rb") as f:
        obj = pickle.load(f)
    if isinstance(obj, tuple) and len(obj) == 2:
        return obj[0], obj[1]
    return obj, obj


def _load_models():
    if not _tf_available():
        raise RuntimeError("TensorFlow unavailable.")
    if _MODEL_CACHE["temp"] is None:
        if not TEMP_MODEL_PATH.exists() or not RAIN_MODEL_PATH.exists():
            raise FileNotFoundError("Model .keras files not found. Train models first.")
        _MODEL_CACHE["temp"] = _keras_load(TEMP_MODEL_PATH)
        _MODEL_CACHE["rain"] = _keras_load(RAIN_MODEL_PATH)
    return _MODEL_CACHE["temp"], _MODEL_CACHE["rain"]


def get_model_metrics() -> Dict:
    if not METRICS_PATH.exists():
        return {}
    with open(METRICS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def models_available() -> bool:
    return (
        TEMP_MODEL_PATH.exists()
        and RAIN_MODEL_PATH.exists()
        and SCALER_PATH.exists()
        and _tf_available()
    )


# ── Feature engineering ──────────────────────────────────────────────────────

def prepare_model_frame(df: pd.DataFrame) -> pd.DataFrame:
    frame = df.sort_values(["station_name", "date_of_record"]).copy()
    frame["date_of_record"] = pd.to_datetime(frame["date_of_record"], errors="coerce")

    doy   = frame["date_of_record"].dt.dayofyear.astype(float)
    month = frame["date_of_record"].dt.month.astype(float)

    frame["day_sin"]   = np.sin(2 * np.pi * doy   / 366)
    frame["day_cos"]   = np.cos(2 * np.pi * doy   / 366)
    frame["month_sin"] = np.sin(2 * np.pi * month / 12)
    frame["month_cos"] = np.cos(2 * np.pi * month / 12)

    grp = frame.groupby("station_name", group_keys=False)
    frame["temp_7d_mean"] = grp[TEMP_COL].transform(lambda s: s.rolling(7, min_periods=1).mean())
    frame["rain_7d_mean"] = grp[RAIN_COL].transform(lambda s: s.rolling(7, min_periods=1).mean())
    frame["temp_lag_1"]   = grp[TEMP_COL].shift(1).fillna(frame[TEMP_COL])
    frame["rain_lag_1"]   = grp[RAIN_COL].shift(1).fillna(frame[RAIN_COL])
    return frame


def _inverse(scaled: float, scaler: MinMaxScaler, feature: str, features: List[str]) -> float:
    idx = features.index(feature)
    return float(scaled * scaler.data_range_[idx] + scaler.data_min_[idx])


def _confidence_bounds(value: float, metrics: Dict, day: int, min_margin: float):
    rmse = float(metrics.get("rmse", min_margin))
    margin = max(min_margin, rmse * (1 + day * 0.06))
    conf   = max(0.45, min(0.95, 1 - (rmse / max(abs(value), rmse * 3, 1)) - day * 0.01))
    return round(value - margin, 2), round(value + margin, 2), round(conf, 2)


# ── Heuristic fallback ────────────────────────────────────────────────────────

def _heuristic_forecast(city: str, horizon: int = 14) -> List[Dict]:
    history = get_city_records(city)
    if history.empty or len(history) < 7:
        raise ValueError(f"No data for station: {city}")

    recent    = history.tail(14)
    temp_base = float(recent[TEMP_COL].mean())
    rain_base = float(recent[RAIN_COL].mean())
    temp_std  = max(0.8, float(recent[TEMP_COL].std() or 0.8))
    rain_std  = max(1.5, float(recent[RAIN_COL].std() or 1.5))

    forecast = []
    for day in range(1, horizon + 1):
        temp = round(temp_base + 0.15 * day, 2)
        rain = round(max(0.0, rain_base + (day % 3) * 1.2), 2)
        conf = round(max(0.50, 0.88 - day * 0.02), 2)
        forecast.append({
            "day":               day,
            "temperature":       temp,
            "temperature_lower": round(temp - temp_std, 2),
            "temperature_upper": round(temp + temp_std, 2),
            "rainfall":          rain,
            "rainfall_lower":    round(max(0.0, rain - rain_std), 2),
            "rainfall_upper":    round(rain + rain_std, 2),
            "confidence":        conf,
        })
    return forecast


# ── Main forecast function ────────────────────────────────────────────────────

def generate_forecast(city: str, horizon: int = 14) -> List[Dict]:
    horizon   = max(1, min(int(horizon), 14))
    cache_key = (city.lower(), horizon)

    cached = _FORECAST_CACHE.get(cache_key)
    if cached and time.time() - cached[0] < FORECAST_CACHE_TTL:
        return cached[1]

    # Try LSTM models first
    if models_available():
        try:
            forecast = _lstm_forecast(city, horizon)
            _FORECAST_CACHE[cache_key] = (time.time(), forecast)
            return forecast
        except Exception as e:
            print(f"[ml_service] LSTM forecast failed for {city}: {e}. Using heuristic.")

    # Fallback
    forecast = _heuristic_forecast(city, horizon)
    _FORECAST_CACHE[cache_key] = (time.time(), forecast)
    return forecast


def _seasonal_climatology(history: pd.DataFrame, target_doy: int, col: str, window: int = 25) -> float | None:
    """
    Return the historical mean of `col` for days-of-year within ±window of target_doy.
    Uses wraparound for Jan/Dec boundary. Returns None if fewer than 5 matching rows.
    """
    h = history.copy()
    h["_doy"] = pd.to_datetime(h["date_of_record"]).dt.dayofyear
    h[col] = pd.to_numeric(h[col], errors="coerce")

    # Build set of matching doys (wrap-around)
    doys = set((target_doy - window + i) % 365 + 1 for i in range(2 * window + 1))
    subset = h[h["_doy"].isin(doys)][col].dropna()
    return float(subset.mean()) if len(subset) >= 5 else None


def _lstm_forecast(city: str, horizon: int) -> List[Dict]:
    history = get_city_records(city)
    if history.empty:
        raise ValueError(f"No data for station: {city}")

    scaler_temp, scaler_rain = _load_scaler()
    temp_model, rain_model   = _load_models()
    metrics                  = get_model_metrics()

    model_frame = prepare_model_frame(history.copy())

    # Pad if we don't have enough rows for the LSTM window
    while len(model_frame) < SEQUENCE_LEN:
        pad = model_frame.iloc[-1:].copy()
        pad["date_of_record"] = pad["date_of_record"].values[0] + pd.Timedelta(days=1)
        model_frame = pd.concat([model_frame, pad], ignore_index=True)
        model_frame = prepare_model_frame(model_frame)

    last_date = pd.to_datetime(history["date_of_record"].iloc[-1])

    forecast: List[Dict] = []
    for day in range(1, horizon + 1):
        # ── LSTM raw prediction ───────────────────────────────────────────
        t_win   = model_frame[TEMPERATURE_MODEL_FEATURES].tail(SEQUENCE_LEN)
        t_sc    = scaler_temp.transform(t_win).astype(np.float32)
        t_pred  = float(temp_model.predict(t_sc.reshape(1, SEQUENCE_LEN, -1), verbose=0)[0][0])
        temp_lstm = _inverse(t_pred, scaler_temp, TEMP_COL, TEMPERATURE_MODEL_FEATURES)

        r_win   = model_frame[RAIN_MODEL_FEATURES].tail(SEQUENCE_LEN)
        r_sc    = scaler_rain.transform(r_win).astype(np.float32)
        r_pred  = float(rain_model.predict(r_sc.reshape(1, SEQUENCE_LEN, -1), verbose=0)[0][0])
        rain_lstm = max(0.0, _inverse(r_pred, scaler_rain, RAIN_COL, RAIN_MODEL_FEATURES))

        # ── Seasonal climatology for this forecast calendar day ───────────
        fc_date = last_date + pd.Timedelta(days=day)
        fc_doy  = int(fc_date.dayofyear)

        s_temp = _seasonal_climatology(history, fc_doy, TEMP_COL)
        s_rain = _seasonal_climatology(history, fc_doy, RAIN_COL)

        # ── Blend: weight shifts toward climatology as horizon grows ──────
        # Day 1: 85% LSTM + 15% climatology  (trust model for near-term)
        # Day 7: 50% LSTM + 50% climatology
        # Day 14: 20% LSTM + 80% climatology (seasonal pattern dominates)
        alpha = min(0.80, 0.15 + (day - 1) * 0.05)   # 0.15 → 0.80

        temp = (1 - alpha) * temp_lstm + alpha * s_temp if s_temp is not None else temp_lstm
        rain = max(0.0, (1 - alpha) * rain_lstm + alpha * s_rain) if s_rain is not None else rain_lstm

        # ── Confidence bounds ─────────────────────────────────────────────
        temp_lo, temp_hi, temp_conf = _confidence_bounds(temp, metrics.get("temperature", {}), day, 0.8)
        rain_lo, rain_hi, rain_conf = _confidence_bounds(rain, metrics.get("rainfall",    {}), day, 1.5)

        forecast.append({
            "day":               day,
            "temperature":       round(temp, 2),
            "temperature_lower": round(temp_lo, 2),
            "temperature_upper": round(temp_hi, 2),
            "rainfall":          round(rain, 2),
            "rainfall_lower":    round(max(0.0, rain_lo), 2),
            "rainfall_upper":    round(max(0.0, rain_hi), 2),
            "confidence":        round(min(temp_conf, rain_conf), 2),
            "seasonal_temp":     round(s_temp, 2) if s_temp is not None else None,
            "seasonal_rain":     round(s_rain, 2) if s_rain is not None else None,
        })

        # ── Roll window forward with blended prediction ───────────────────
        next_row = model_frame.iloc[-1:].copy()
        next_row["date_of_record"] = next_row["date_of_record"].values[0] + pd.Timedelta(days=1)
        next_row[TEMP_COL] = temp
        next_row[RAIN_COL] = rain
        model_frame = pd.concat([model_frame, next_row], ignore_index=True)
        model_frame = prepare_model_frame(model_frame.tail(SEQUENCE_LEN + 15))

    return forecast


# ── Payload builders ──────────────────────────────────────────────────────────

def generate_forecast_payload(city: str) -> Dict:
    fourteen = generate_forecast(city, horizon=14)
    return {
        "city":         city,
        "seven_day":    fourteen[:7],
        "fourteen_day": fourteen,
        "metrics":      get_model_metrics(),
        "model_used":   "lstm" if models_available() else "heuristic",
    }


def generate_all_city_forecasts(horizon: int = 14, limit: int = 50) -> List[Dict]:
    horizon   = max(1, min(int(horizon), 14))
    limit     = max(1, min(int(limit), 1000))
    cache_key = (horizon, limit)

    cached = _ALL_CITY_CACHE.get(cache_key)
    if cached and time.time() - cached[0] < FORECAST_CACHE_TTL:
        return cached[1]

    stations = get_all_cities()[:limit]
    results: List[Dict] = []

    for station in stations:
        name = station["station_name"]
        try:
            forecast = generate_forecast(name, horizon=horizon)
            enriched = [enrich_forecast_record(name, f, f["day"]) for f in forecast]
            results.append({**station, "forecast": enriched})
        except Exception as e:
            print(f"[ml_service] Skipping {name}: {e}")

    _ALL_CITY_CACHE[cache_key] = (time.time(), results)
    return results


# ── Training entry-point (offline only) ──────────────────────────────────────

def train_models(epochs: int = 18):
    """
    NOT called at runtime. Use backend/scripts/train_offline.py instead.
    """
    raise NotImplementedError(
        "Runtime training is disabled. "
        "Run: python backend/scripts/train_offline.py"
    )
