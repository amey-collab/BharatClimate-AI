from sqlalchemy import Column, Integer, String, Float, DateTime, Text, UniqueConstraint
from sqlalchemy.sql import func
from .database import Base


class AlertRecord(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    city = Column(String, index=True)
    state = Column(String)
    alert_type = Column(String)
    severity = Column(String)
    probability = Column(Float, default=0.0)
    impact_level = Column(String, default="Moderate")
    forecast_day = Column(Integer, default=1)
    message = Column(Text)
    value = Column(Float)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class CityCoordinate(Base):
    __tablename__ = "city_coordinates"
    __table_args__ = (UniqueConstraint("city", "state", name="uq_city_state_coordinates"),)

    id = Column(Integer, primary_key=True, index=True)
    city = Column(String, index=True, nullable=False)
    state = Column(String, index=True, nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    source = Column(String, default="verified_static")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
