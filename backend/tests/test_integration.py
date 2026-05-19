import unittest

<<<<<<< HEAD:Backend/tests/test_integration.py
from ML1.anomaly import AnomalyDetector
from ML1.compliance import CONSENT_LIMITS
from api.routes import sensors_latest
from simulator.calibration import get_consent_limits
from simulator.generator import WastewaterSimulator
from simulator.scenarios import AnomalyManager
=======
from backend.ML1.anomaly import AnomalyDetector
from backend.ML1.compliance import CONSENT_LIMITS
from backend.api.routes import sensors_latest
from backend.simulator.calibration import get_consent_limits
from backend.simulator.generator import WastewaterSimulator
from backend.simulator.scenarios import AnomalyManager
>>>>>>> 4614cf521b8516070bebd6b6371fcb957b7e09e8:backend/tests/test_integration.py


class IntegrationTestCase(unittest.TestCase):

    def test_compliance_uses_calibrated_limits(self):
        self.assertEqual(CONSENT_LIMITS, get_consent_limits())

    def test_anomaly_score_uses_zero_to_one_hundred_scale(self):
        detector = AnomalyDetector()
        detector.fit_from_uci_simulation(n_samples=300)
        score = detector.score({
            "ph": 7.8,
            "cod": 320,
            "bod": 180,
            "tss": 250,
            "temperature": 20,
            "toxicity": 0.15,
        })

        self.assertGreaterEqual(score, 0)
        self.assertLessEqual(score, 100)

    def test_anomaly_reason_matches_anomaly_flag(self):
        reason = AnomalyDetector._build_reason(
            z_scores={"ph": 1.2, "cod": 0.4},
            driving_feature="ph",
            anomaly_score=51.0,
            is_anomaly=True,
        )

        self.assertNotEqual(reason, "Sensor pattern appears normal")

    def test_generator_can_apply_anomaly_manager(self):
        manager = AnomalyManager(auto_inject=False, seed=42)
        simulator = WastewaterSimulator(seed=42, anomaly_manager=manager)

        normal = simulator.generate()["readings"]
        manager.trigger("sudden_dump")
        anomalous = simulator.generate()["readings"]

        self.assertGreater(anomalous["cod"], normal["cod"])
        self.assertTrue(manager.is_active)

    def test_api_latest_sensor_payload_is_enriched(self):
        payload = sensors_latest()
        self.assertIn("timestamp", payload)
        self.assertIn("readings", payload)
        self.assertIn("compliance", payload)
        self.assertIn("anomaly", payload)
        self.assertIn("predictions", payload)
        self.assertIn("risk_score", payload)
        self.assertIn("scenario_status", payload)


if __name__ == "__main__":
    unittest.main()
