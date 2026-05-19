import unittest

<<<<<<< HEAD:Backend/tests/test_compliance.py
from ML1.compliance import check_compliance
=======
from backend.ML1.compliance import check_compliance
>>>>>>> 4614cf521b8516070bebd6b6371fcb957b7e09e8:backend/tests/test_compliance.py


class ComplianceTestCase(unittest.TestCase):

    def test_compliant_reading(self):
        reading = {
            "ph": 7.5,
            "cod": 300,
            "bod": 200,
            "tss": 100,
            "temperature": 30,
            "toxicity": 0.2,
        }

        result = check_compliance(reading)

        self.assertEqual(result["status"], "COMPLIANT")
        self.assertEqual(result["violations"], [])
        self.assertEqual(result["warnings"], [])

    def test_cod_warning_near_limit(self):
        reading = {
            "cod": 440,
            "ph": 7.0,
            "bod": 100,
            "tss": 50,
            "temperature": 25,
            "toxicity": 0.1,
        }

        result = check_compliance(reading)

        self.assertEqual(result["status"], "WARNING")
        self.assertEqual(len(result["warnings"]), 1)
        self.assertEqual(result["warnings"][0]["parameter"], "cod")
        self.assertEqual(result["violations"], [])

    def test_cod_violation_above_limit(self):
        reading = {
            "cod": 520,
            "ph": 7.0,
            "bod": 100,
            "tss": 50,
            "temperature": 25,
            "toxicity": 0.1,
        }

        result = check_compliance(reading)

        self.assertEqual(result["status"], "VIOLATION")
        self.assertEqual(len(result["violations"]), 1)
        self.assertEqual(result["violations"][0]["parameter"], "cod")

    def test_ph_below_minimum_is_violation(self):
        reading = {
            "ph": 5.9,
            "cod": 100,
            "bod": 100,
            "tss": 50,
            "temperature": 25,
            "toxicity": 0.1,
        }

        result = check_compliance(reading)

        self.assertEqual(result["status"], "VIOLATION")
        self.assertEqual(len(result["violations"]), 1)
        self.assertEqual(result["violations"][0]["parameter"], "ph")

    def test_violation_and_warning_combined_returns_violation(self):
        reading = {
            "cod": 520,
            "bod": 340,
            "ph": 7.2,
            "tss": 100,
            "temperature": 25,
            "toxicity": 0.2,
        }

        result = check_compliance(reading)

        self.assertEqual(result["status"], "VIOLATION")
        self.assertEqual(len(result["violations"]), 1)
        self.assertEqual(len(result["warnings"]), 1)
        self.assertEqual({issue["parameter"] for issue in result["violations"]}, {"cod"})
        self.assertEqual({issue["parameter"] for issue in result["warnings"]}, {"bod"})
