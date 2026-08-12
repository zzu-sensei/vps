import math
from datetime import timedelta

from .schemas import ForecastPoint


def forecast_load(
    history: list[tuple], horizon_hours: int
) -> tuple[list[ForecastPoint], dict[str, float | int | str]]:
    """Forecast hourly power with linear trend and hour-of-day residual seasonality."""
    if len(history) < 3:
        raise ValueError("at least 3 hourly data points are required")

    values = [point[1] for point in history]
    count = len(values)
    x_mean = (count - 1) / 2
    y_mean = sum(values) / count
    denominator = sum((idx - x_mean) ** 2 for idx in range(count))
    slope = (
        sum((idx - x_mean) * (value - y_mean) for idx, value in enumerate(values))
        / denominator
        if denominator
        else 0.0
    )
    intercept = y_mean - slope * x_mean

    seasonal: dict[int, list[float]] = {}
    residuals: list[float] = []
    for idx, (timestamp, value) in enumerate(history):
        residual = value - (intercept + slope * idx)
        residuals.append(residual)
        seasonal.setdefault(timestamp.hour, []).append(residual)

    seasonal_mean = {
        hour: sum(items) / len(items) for hour, items in seasonal.items()
    }
    rmse = math.sqrt(sum(item**2 for item in residuals) / count)
    band = max(1.96 * rmse, abs(y_mean) * 0.05)

    result: list[ForecastPoint] = []
    last_timestamp = history[-1][0]
    for step in range(1, horizon_hours + 1):
        timestamp = last_timestamp + timedelta(hours=step)
        predicted = intercept + slope * (count - 1 + step)
        predicted += seasonal_mean.get(timestamp.hour, 0.0)
        predicted = max(0.0, predicted)
        result.append(ForecastPoint(
            timestamp=timestamp,
            predicted_power=round(predicted, 2),
            lower_bound=round(max(0.0, predicted - band), 2),
            upper_bound=round(predicted + band, 2),
        ))

    metrics: dict[str, float | int | str] = {
        "method": "linear_trend_hourly_seasonality",
        "training_points": count,
        "slope_watts_per_hour": round(slope, 4),
        "training_rmse": round(rmse, 2),
    }
    return result, metrics

