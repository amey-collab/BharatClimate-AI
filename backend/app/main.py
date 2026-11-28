import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from .api.routes import router
from .database import Base, engine, SessionLocal
from .models import AlertRecord
from .services.data_service import build_alerts, get_all_cities

app = FastAPI(title="ClimateAI India API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")


@app.on_event("startup")
def startup_event():
    # Create tables
    Base.metadata.create_all(bind=engine)

    # Seed alerts table once (fast — uses pre-processed CSV, never XLSX)
    db = SessionLocal()
    try:
        if db.query(AlertRecord).count() == 0:
            for alert in build_alerts():
                db.add(AlertRecord(
                    city=alert["city"],
                    state=alert["state"],
                    alert_type=alert["alert_type"],
                    severity=alert["severity"],
                    probability=alert["probability"],
                    impact_level=alert["impact_level"],
                    forecast_day=alert["forecast_day"],
                    message=alert["message"],
                    value=alert["value"],
                ))
            db.commit()
    finally:
        db.close()


@app.get("/health")
def health():
    return {"status": "ok", "version": "2.0.0"}
