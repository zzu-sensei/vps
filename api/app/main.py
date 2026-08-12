import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, Query, status

from .config import get_settings
from .db import Database
from .forecast import forecast_load
from .mqtt_service import MQTTService
from .schemas import MeasurementIn

logging.basicConfig(level=logging.INFO)
settings = get_settings()
db = Database(settings.database_url)
mqtt_service = MQTTService(
    db, settings.mqtt_host, settings.mqtt_port, settings.mqtt_username,
    settings.mqtt_password, settings.mqtt_topic,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.open()
    mqtt_service.start()
    yield
    mqtt_service.stop()
    db.close()


app = FastAPI(
    title="STM32 Power Monitoring Platform",
    version="0.1.0",
    description="MQTT ingestion, electrical telemetry API and short-term load forecast.",
    lifespan=lifespan,
)


def require_api_key(x_api_key: str = Header(default="")) -> None:
    if not settings.api_key or x_api_key != settings.api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid API key")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/v1/measurements", status_code=201, dependencies=[Depends(require_api_key)])
def create_measurement(item: MeasurementIn):
    return {"inserted": db.insert(item)}


@app.get("/api/v1/devices")
def list_devices():
    return {"items": db.devices()}


@app.get("/api/v1/measurements")
def list_measurements(
    device_id: str = Query(min_length=1, max_length=64),
    hours: int = Query(default=24, ge=1, le=24 * 90),
    limit: int = Query(default=1000, ge=1, le=10000),
):
    return {"items": db.measurements(device_id, hours, limit)}


@app.get("/api/v1/summary")
def get_summary(
    device_id: str = Query(min_length=1, max_length=64),
    hours: int = Query(default=24, ge=1, le=24 * 90),
):
    result = db.summary(device_id, hours)
    if result is None:
        raise HTTPException(status_code=404, detail="no measurements found")
    return result


@app.get("/api/v1/forecast")
def get_forecast(
    device_id: str = Query(min_length=1, max_length=64),
    horizon_hours: int = Query(default=24, ge=1, le=168),
    history_hours: int = Query(default=24 * 14, ge=3, le=24 * 90),
):
    history = db.hourly_power(device_id, history_hours)
    try:
        points, metrics = forecast_load(history, horizon_hours)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"device_id": device_id, "metrics": metrics, "forecast": points}

