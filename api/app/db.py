import json
from datetime import datetime, timedelta, timezone
from typing import Any

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .schemas import MeasurementIn


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS measurements (
    id BIGSERIAL PRIMARY KEY,
    device_id VARCHAR(64) NOT NULL,
    measured_at TIMESTAMPTZ NOT NULL,
    voltage DOUBLE PRECISION NOT NULL,
    current DOUBLE PRECISION NOT NULL,
    active_power DOUBLE PRECISION NOT NULL,
    power_factor DOUBLE PRECISION NOT NULL,
    frequency DOUBLE PRECISION NOT NULL,
    energy_kwh DOUBLE PRECISION NOT NULL DEFAULT 0,
    temperature DOUBLE PRECISION,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(device_id, measured_at)
);
CREATE INDEX IF NOT EXISTS idx_measurements_device_time
    ON measurements(device_id, measured_at DESC);
"""


class Database:
    def __init__(self, url: str):
        self.pool = ConnectionPool(url, min_size=1, max_size=5, open=False)

    def open(self) -> None:
        self.pool.open(wait=True)
        with self.pool.connection() as conn:
            conn.execute(SCHEMA_SQL)

    def close(self) -> None:
        self.pool.close()

    def insert(self, item: MeasurementIn) -> bool:
        sql = """
        INSERT INTO measurements (
            device_id, measured_at, voltage, current, active_power,
            power_factor, frequency, energy_kwh, temperature, metadata
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
        ON CONFLICT (device_id, measured_at) DO NOTHING
        RETURNING id
        """
        values = (
            item.device_id, item.timestamp, item.voltage, item.current,
            item.active_power, item.power_factor, item.frequency,
            item.energy_kwh, item.temperature, json.dumps(item.metadata),
        )
        with self.pool.connection() as conn:
            return conn.execute(sql, values).fetchone() is not None

    def devices(self) -> list[dict[str, Any]]:
        sql = """
        SELECT device_id, MAX(measured_at) AS last_seen,
               COUNT(*) AS sample_count,
               ROUND(AVG(active_power)::numeric, 2) AS average_power
        FROM measurements GROUP BY device_id ORDER BY device_id
        """
        with self.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                return list(cur.execute(sql).fetchall())

    def measurements(
        self, device_id: str, hours: int, limit: int
    ) -> list[dict[str, Any]]:
        since = datetime.now(timezone.utc) - timedelta(hours=hours)
        sql = """
        SELECT device_id, measured_at AS timestamp, voltage, current,
               active_power, power_factor, frequency, energy_kwh,
               temperature, metadata
        FROM measurements
        WHERE device_id = %s AND measured_at >= %s
        ORDER BY measured_at DESC LIMIT %s
        """
        with self.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                return list(cur.execute(sql, (device_id, since, limit)).fetchall())

    def summary(self, device_id: str, hours: int) -> dict[str, Any] | None:
        since = datetime.now(timezone.utc) - timedelta(hours=hours)
        sql = """
        SELECT COUNT(*) AS samples,
               ROUND(AVG(active_power)::numeric, 2) AS average_power,
               ROUND(MAX(active_power)::numeric, 2) AS peak_power,
               ROUND(AVG(voltage)::numeric, 2) AS average_voltage,
               ROUND(AVG(power_factor)::numeric, 4) AS average_power_factor,
               ROUND(AVG(frequency)::numeric, 3) AS average_frequency,
               MAX(measured_at) AS last_seen
        FROM measurements WHERE device_id = %s AND measured_at >= %s
        """
        with self.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                row = cur.execute(sql, (device_id, since)).fetchone()
        if not row or row["samples"] == 0:
            return None
        return dict(row)

    def hourly_power(self, device_id: str, hours: int) -> list[tuple[datetime, float]]:
        since = datetime.now(timezone.utc) - timedelta(hours=hours)
        sql = """
        SELECT date_trunc('hour', measured_at) AS hour,
               AVG(active_power) AS power
        FROM measurements
        WHERE device_id = %s AND measured_at >= %s
        GROUP BY hour ORDER BY hour
        """
        with self.pool.connection() as conn:
            rows = conn.execute(sql, (device_id, since)).fetchall()
        return [(row[0], float(row[1])) for row in rows]

