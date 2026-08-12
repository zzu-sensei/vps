from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field, field_validator


class MeasurementIn(BaseModel):
    device_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    voltage: float = Field(ge=0, le=1000)
    current: float = Field(ge=0, le=1000)
    active_power: float = Field(ge=-1_000_000, le=1_000_000)
    power_factor: float = Field(ge=-1, le=1)
    frequency: float = Field(ge=0, le=100)
    energy_kwh: float = Field(default=0, ge=0)
    temperature: float | None = Field(default=None, ge=-100, le=300)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("timestamp")
    @classmethod
    def ensure_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class ForecastPoint(BaseModel):
    timestamp: datetime
    predicted_power: float
    lower_bound: float
    upper_bound: float

