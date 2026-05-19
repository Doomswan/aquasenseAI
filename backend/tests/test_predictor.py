import time
import unittest

<<<<<<< HEAD:Backend/tests/test_predictor.py
from ML1.compliance import check_compliance
from ML1.predictor import BreachPredictor
=======
from backend.ML1.compliance import check_compliance
from backend.ML1.predictor import BreachPredictor
>>>>>>> 4614cf521b8516070bebd6b6371fcb957b7e09e8:backend/tests/test_predictor.py


class BreachPredictorTestCase(unittest.TestCase):

    def _build_timeseries(self, num_points: int, interval_seconds: float, values: list[float]):
        now = time.time()
        return [(now + i * interval_seconds, values[i]) for i in range(num_points)]

    def test_detects_cod_breach_trend(self):
        predictor = BreachPredictor(window_size=30, horizon_minutes=60)
        now = time.time()

        for i in range(30):
            predictor.add_reading(
                now + i * 3,
                {
                    "ph": 7.5,
                    "cod": 250 + i * 5,
                    "bod": 180,
                    "tss": 200,
                    "temperature": 20,
                    "toxicity": 0.15,
                },
            )

        predictions = predictor.predict_breaches()

        self.assertTrue(predictions)
        self.assertEqual(predictions[0]["parameter"], "cod")
        self.assertIn("projected_value", predictions[0])
        self.assertIn("limit", predictions[0])
        self.assertIn("minutes_until_breach", predictions[0])
        self.assertGreater(predictions[0]["minutes_until_breach"], 0)

    def test_no_predictions_for_flat_readings(self):
        predictor = BreachPredictor(window_size=30, horizon_minutes=60)
        now = time.time()

        for i in range(30):
            predictor.add_reading(
                now + i * 3,
                {
                    "ph": 7.5,
                    "cod": 300,
                    "bod": 180,
                    "tss": 200,
                    "temperature": 20,
                    "toxicity": 0.15,
                },
            )

        self.assertEqual(predictor.predict_breaches(), [])

    def test_does_not_alert_when_trending_away_from_limit(self):
        predictor = BreachPredictor(window_size=30, horizon_minutes=60)
        now = time.time()

        for i in range(30):
            predictor.add_reading(
                now + i * 3,
                {
                    "ph": 7.8,
                    "cod": 470 - i * 2,
                    "bod": 180,
                    "tss": 200,
                    "temperature": 20,
                    "toxicity": 0.15,
                },
            )

        self.assertEqual(predictor.predict_breaches(), [])

    def test_prediction_before_compliance_violation(self):
        predictor = BreachPredictor(window_size=30, horizon_minutes=60)
        now = time.time()

        readings = []
        for i in range(30):
            reading = {
                "ph": 7.5,
                "cod": 300 + i * 3,
                "bod": 180,
                "tss": 200,
                "temperature": 20,
                "toxicity": 0.15,
            }
            readings.append(reading)
            predictor.add_reading(now + i * 3, reading)

        predictions = predictor.predict_breaches()
        compliance = check_compliance(readings[-1])

        self.assertTrue(predictions)
        self.assertEqual(compliance["status"], "COMPLIANT")
        self.assertEqual(predictions[0]["parameter"], "cod")
        self.assertLess(readings[-1]["cod"], 500)


if __name__ == "__main__":
    unittest.main()
