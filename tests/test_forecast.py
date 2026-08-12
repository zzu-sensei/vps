import unittest
from datetime import datetime, timedelta, timezone

from api.app.forecast import forecast_load


class ForecastTests(unittest.TestCase):
    def test_forecast_shape_and_non_negative_bounds(self):
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        history = [(start + timedelta(hours=i), 100 + i * 2) for i in range(48)]
        points, metrics = forecast_load(history, 24)
        self.assertEqual(len(points), 24)
        self.assertEqual(metrics["training_points"], 48)
        self.assertTrue(all(point.lower_bound >= 0 for point in points))
        self.assertTrue(all(point.upper_bound >= point.predicted_power for point in points))

    def test_requires_three_points(self):
        with self.assertRaises(ValueError):
            forecast_load([], 1)


if __name__ == "__main__":
    unittest.main()

