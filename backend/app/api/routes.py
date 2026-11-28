from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel

from ..services.data_service import (
    get_all_cities,
    get_all_states,
    get_latest_record,
    get_dashboard_summary,
    get_analytics,
    build_alerts,
    enrich_forecast_record,
)
from ..services.ml_service import (
    generate_forecast,
    generate_forecast_payload,
    generate_all_city_forecasts,
    get_model_metrics,
    models_available,
)
from ..models import AlertRecord
from ..database import SessionLocal

router = APIRouter()


# ── Health / meta ─────────────────────────────────────────────────────────────

@router.get("/")
def root():
    return {
        "message": "ClimateAI India API v2",
        "models_loaded": models_available(),
    }


# ── Station / geo data ────────────────────────────────────────────────────────

@router.get("/cities")
def get_cities():
    return get_all_cities()


@router.get("/states")
def get_states():
    return get_all_states()


# ── Forecast endpoints ────────────────────────────────────────────────────────

@router.get("/forecast/{city}")
def get_forecast(city: str, days: int = 14):
    try:
        return generate_forecast_payload(city)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/forecast-cities")
def forecast_cities(days: int = 14, limit: int = 50):
    """
    All-stations forecast for the map digital twin.
    Returns per-station 14-day forecasts enriched with risk scores.
    Cached for 30 min.
    """
    try:
        return generate_all_city_forecasts(horizon=days, limit=limit)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ── Risk endpoint ─────────────────────────────────────────────────────────────

@router.get("/risk/{city}")
def get_risk(city: str, day: int = 7):
    latest = get_latest_record(city)
    if not latest:
        raise HTTPException(status_code=404, detail=f"Station not found: {city}")
    try:
        day = max(1, min(int(day), 14))
        fc  = generate_forecast(city, horizon=day)
        return enrich_forecast_record(city, fc[day - 1], day)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ── Predict (single station, POST) ───────────────────────────────────────────

class PredictRequest(BaseModel):
    station_name: str
    days: int = 14


@router.post("/predict")
def predict(payload: PredictRequest):
    try:
        days     = max(1, min(int(payload.days), 14))
        forecast = generate_forecast(payload.station_name, horizon=days)
        enriched = [enrich_forecast_record(payload.station_name, f, f["day"]) for f in forecast]
        latest   = get_latest_record(payload.station_name)
        return {
            **latest,
            "station_name": payload.station_name,
            "seven_day":    enriched[:7],
            "fourteen_day": enriched,
            "forecast":     enriched,
            "metrics":      get_model_metrics(),
            "model_used":   "lstm" if models_available() else "heuristic",
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ── Dashboard / analytics ─────────────────────────────────────────────────────

@router.get("/dashboard-summary")
def dashboard_summary():
    return get_dashboard_summary()


@router.get("/analytics")
def analytics():
    return get_analytics()


# ── Alerts ────────────────────────────────────────────────────────────────────

@router.get("/alerts")
def get_alerts():
    db = SessionLocal()
    try:
        alerts = db.query(AlertRecord).order_by(AlertRecord.created_at.desc()).all()
        return [
            {
                "id":           a.id,
                "city":         a.city,
                "station_name": a.city,
                "state":        a.state,
                "alert_type":   a.alert_type,
                "severity":     a.severity,
                "probability":  a.probability,
                "impact_level": a.impact_level,
                "forecast_day": a.forecast_day,
                "message":      a.message,
                "value":        a.value,
                "created_at":   a.created_at.isoformat() if a.created_at else None,
            }
            for a in alerts
        ]
    finally:
        db.close()


# ── Map heatmap snapshot (fast, dataset-only) ─────────────────────────────────

@router.get("/heatmap-snapshot")
def heatmap_snapshot():
    """Current-state snapshot for map initial load. Uses dataset values, no ML."""
    cities = get_all_cities()
    return {
        "stations": cities,
        "total":    len(cities),
    }


@router.get("/cache-clear")
def cache_clear():
    """Dev utility — busts all in-process forecast caches."""
    from ..services.ml_service import _FORECAST_CACHE, _ALL_CITY_CACHE, _MODEL_CACHE
    from ..services import data_service as ds
    _FORECAST_CACHE.clear()
    _ALL_CITY_CACHE.clear()
    _MODEL_CACHE["temp"] = None
    _MODEL_CACHE["rain"] = None
    ds._df_cache = None
    return {"cleared": True}


# ── Model info ────────────────────────────────────────────────────────────────

@router.get("/model-info")
def model_info():
    return {
        "models_available": models_available(),
        "metrics":          get_model_metrics(),
    }
