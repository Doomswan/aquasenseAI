import unittest

<<<<<<< HEAD:Backend/tests/test_pipeline.py
from simulator import WastewaterSimulator
from services.pipeline import ProcessingPipeline
=======
from backend.simulator import WastewaterSimulator
from backend.services.pipeline import ProcessingPipeline
>>>>>>> 4614cf521b8516070bebd6b6371fcb957b7e09e8:backend/tests/test_pipeline.py


class ProcessingPipelineTestCase(unittest.TestCase):

    def test_simulator_payload_processes_through_ml1(self):
        simulator = WastewaterSimulator(
            seed=42,
            sample_interval_seconds=600,
            enable_anomalies=False,
        )
        pipeline = ProcessingPipeline(prediction_min_points=5)

        result = None
        for _ in range(6):
            result = pipeline.process_reading(simulator.generate())

        self.assertIsNotNone(result)
        self.assertIn("readings", result)
        self.assertIn("compliance", result)
        self.assertIn("anomaly", result)
        self.assertIn("predictions", result)
        self.assertIn("risk_score", result)
        self.assertIn("alert_level", result)
        self.assertIn(result["alert_level"], {
            "COMPLIANT",
            "WARNING",
            "PREDICTED_BREACH",
            "ANOMALY",
            "VIOLATION",
        })

    def test_manual_scenario_is_exposed_on_payload(self):
        simulator = WastewaterSimulator(
            seed=42,
            sample_interval_seconds=600,
            enable_anomalies=False,
        )
        simulator.trigger_anomaly("sudden_dump")
        payload = simulator.generate()

        self.assertTrue(payload["scenario"]["is_active"])
        self.assertEqual(payload["scenario"]["type"], "sudden_dump")


if __name__ == "__main__":
    unittest.main()
