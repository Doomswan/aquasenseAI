"""
Validation helpers for UCI Water Treatment Plant rows and AquaSense readings.

This module has two jobs:
- sanity-check raw UCI-style rows before using them for calibration
- adapt final-effluent UCI fields into the simplified ML1 sensor schema
"""

from __future__ import annotations

import math
from typing import Any

try:
<<<<<<< HEAD:Backend/prediction/verification.py
    from ML1.compliance import CONSENT_LIMITS, check_compliance
=======
    from backend.ML1.compliance import CONSENT_LIMITS, check_compliance
>>>>>>> 4614cf521b8516070bebd6b6371fcb957b7e09e8:backend/prediction/verification.py
except ImportError:
    import sys
    from pathlib import Path

    sys.path.append(str(Path(__file__).resolve().parents[1]))
    from ML1.compliance import CONSENT_LIMITS, check_compliance


EXPECTED_ATTRIBUTES = [
    "Q-E", "ZN-E", "PH-E", "DBO-E", "DQO-E", "SS-E", "SSV-E", "SED-E", "COND-E",
    "PH-P", "DBO-P", "SS-P", "SSV-P", "SED-P", "COND-P",
    "PH-D", "DBO-D", "DQO-D", "SS-D", "SSV-D", "SED-D", "COND-D",
    "PH-S", "DBO-S", "DQO-S", "SS-S", "SSV-S", "SED-S", "COND-S",
    "RD-DBO-P", "RD-SS-P", "RD-SED-P", "RD-DBO-S", "RD-DQO-S",
    "RD-DBO-G", "RD-DQO-G", "RD-SS-G", "RD-SED-G",
]

ATTRIBUTE_NAMES = {
    "Q-E": "Influent Flow Rate",
    "ZN-E": "Zinc Concentration (Influent)",
    "PH-E": "Influent pH",
    "DBO-E": "Influent BOD",
    "DQO-E": "Influent COD",
    "SS-E": "Influent Suspended Solids",
    "SSV-E": "Influent Volatile Suspended Solids",
    "SED-E": "Influent Sediments",
    "COND-E": "Influent Conductivity",
    "PH-P": "Primary Treatment pH",
    "DBO-P": "Primary Treatment BOD",
    "SS-P": "Primary Treatment Suspended Solids",
    "SSV-P": "Primary Treatment Volatile Suspended Solids",
    "SED-P": "Primary Treatment Sediments",
    "COND-P": "Primary Treatment Conductivity",
    "PH-D": "Secondary Treatment pH",
    "DBO-D": "Secondary Treatment BOD",
    "DQO-D": "Secondary Treatment COD",
    "SS-D": "Secondary Treatment Suspended Solids",
    "SSV-D": "Secondary Treatment Volatile Suspended Solids",
    "SED-D": "Secondary Treatment Sediments",
    "COND-D": "Secondary Treatment Conductivity",
    "PH-S": "Final Effluent pH",
    "DBO-S": "Final Effluent BOD",
    "DQO-S": "Final Effluent COD",
    "SS-S": "Final Effluent Suspended Solids",
    "SSV-S": "Final Effluent Volatile Suspended Solids",
    "SED-S": "Final Effluent Sediments",
    "COND-S": "Final Effluent Conductivity",
    "RD-DBO-P": "Primary BOD Removal Efficiency",
    "RD-SS-P": "Primary Suspended Solids Removal Efficiency",
    "RD-SED-P": "Primary Sediment Removal Efficiency",
    "RD-DBO-S": "Final BOD Removal Efficiency",
    "RD-DQO-S": "Final COD Removal Efficiency",
    "RD-DBO-G": "Global BOD Removal Efficiency",
    "RD-DQO-G": "Global COD Removal Efficiency",
    "RD-SS-G": "Global Suspended Solids Removal Efficiency",
    "RD-SED-G": "Global Sediment Removal Efficiency",
}

UCI_TO_SENSOR_READING = {
    "PH-S": "ph",
    "DQO-S": "cod",
    "DBO-S": "bod",
    "SS-S": "tss",
}


def _to_float(value: Any) -> float | None:
    """Convert a value to float, returning None for None, empty strings, '?', and non-finite numbers."""
    if value is None:
        return None

    if isinstance(value, str) and value.strip() in {"", "?"}:
        return None

    try:
        converted = float(value)
    except (TypeError, ValueError):
        return None

    if not math.isfinite(converted):
        return None

    return converted


def validate_water_treatment_data(data_instance: dict[str, Any]) -> tuple[bool, str]:
    """
    Validate one raw UCI Water Treatment Plant row for calibration use.

    Missing values represented by "?" are allowed because the UCI dataset uses
    them. Missing columns are not allowed.
    """
    issues = []

    missing_attrs = [attr for attr in EXPECTED_ATTRIBUTES if attr not in data_instance]
    if missing_attrs:
        return False, f"Missing expected attributes: {', '.join(missing_attrs)}"

    for attr in EXPECTED_ATTRIBUTES:
        raw_value = data_instance.get(attr)
        value = _to_float(raw_value)

        if value is None:
            if raw_value is None or (isinstance(raw_value, str) and raw_value.strip() == "?"):
                continue
            issues.append(f"{ATTRIBUTE_NAMES.get(attr, attr)} has non-numeric value: {raw_value}")
            continue

        if "PH" in attr and not (0 <= value <= 14):
            issues.append(f"{ATTRIBUTE_NAMES[attr]} out of physical pH range: {value}")
        elif attr.startswith("RD-") and not (-100 <= value <= 200):
            issues.append(f"{ATTRIBUTE_NAMES[attr]} has unrealistic removal efficiency: {value}%")
        elif not attr.startswith("RD-") and value < 0:
            issues.append(f"{ATTRIBUTE_NAMES.get(attr, attr)} cannot be negative: {value}")

    if issues:
        return False, "; ".join(issues)

    return True, "Valid UCI row."


def uci_row_to_sensor_reading(
    data_instance: dict[str, Any],
    *,
    default_temperature: float = 20.0,
    default_toxicity: float = 0.15,
) -> dict[str, float]:
    """
    Convert a UCI final-effluent row into the ML1 reading schema.

    UCI does not include the demo's temperature/toxicity fields, so sensible
    baseline defaults are supplied for those two.
    """
    reading = {
        "temperature": default_temperature,
        "toxicity": default_toxicity,
    }

    missing = []
    for source_key, target_key in UCI_TO_SENSOR_READING.items():
        value = _to_float(data_instance.get(source_key))
        if value is None:
            missing.append(source_key)
        else:
            reading[target_key] = value

    if missing:
        raise ValueError(f"Cannot convert UCI row; missing numeric fields: {', '.join(missing)}")

    return reading


def validate_sensor_reading(reading: dict[str, Any]) -> tuple[bool, str]:
    """
    Validate a simplified AquaSense reading against Section 82 consent limits.
    """
    numeric_reading = {}
    issues = []

    for param in CONSENT_LIMITS:
        value = _to_float(reading.get(param))

        if value is None:
            issues.append(f"Missing or invalid sensor value: {param}")
        else:
            numeric_reading[param] = value

    if issues:
        return False, "; ".join(issues)

    compliance = check_compliance(numeric_reading)
    if compliance["status"] == "VIOLATION":
        messages = [item["message"] for item in compliance["violations"]]
        return False, "; ".join(messages)

    return True, f"Valid sensor reading: {compliance['status']}."


def validate_wastewater_treatment_data(data_instance: dict[str, Any]) -> tuple[bool, str]:
    """
    Backwards-compatible validator for UCI rows using final-effluent limits.
    """
    is_valid, reason = validate_water_treatment_data(data_instance)
    if not is_valid:
        return is_valid, reason

    try:
        reading = uci_row_to_sensor_reading(data_instance)
    except ValueError as exc:
        return False, str(exc)

    return validate_sensor_reading(reading)


if __name__ == "__main__":
    valid_data = {
        "Q-E": 44101, "ZN-E": 1.5, "PH-E": 7.8, "DBO-E": 188, "DQO-E": 405,
        "SS-E": 174, "SSV-E": 69.4, "SED-E": 5, "COND-E": 1048,
        "PH-P": 7.8, "DBO-P": 189, "SS-P": 150, "SSV-P": 68.7,
        "SED-P": 4.5, "COND-P": 1045,
        "PH-D": 7.8, "DBO-D": 120, "DQO-D": 265, "SS-D": 100,
        "SSV-D": 70, "SED-D": 1.5, "COND-D": 1055,
        "PH-S": 7.7, "DBO-S": 15, "DQO-S": 58, "SS-S": 15,
        "SSV-S": 75, "SED-S": 0.1, "COND-S": 1045,
        "RD-DBO-P": 0, "RD-SS-P": 13.8, "RD-SED-P": 10,
        "RD-DBO-S": 87.5, "RD-DQO-S": 78.1,
        "RD-DBO-G": 92.1, "RD-DQO-G": 85.7, "RD-SS-G": 91.4,
        "RD-SED-G": 98,
    }

    print("UCI:", validate_water_treatment_data(valid_data))
    print("Sensor:", validate_sensor_reading(uci_row_to_sensor_reading(valid_data)))

    invalid_data = valid_data.copy()
    invalid_data["Q-E"] = -100
    print("Negative flow:", validate_water_treatment_data(invalid_data))

    invalid_data_2 = valid_data.copy()
    invalid_data_2["PH-S"] = 15.5
    print("Bad pH:", validate_wastewater_treatment_data(invalid_data_2))

    invalid_data_3 = valid_data.copy()
    del invalid_data_3["COND-S"]
    print("Missing param:", validate_water_treatment_data(invalid_data_3))
