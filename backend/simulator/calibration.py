"""Calibration config loader for the wastewater simulator."""

import json
from pathlib import Path


MODULE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = MODULE_DIR.parent
PROJECT_ROOT = BACKEND_DIR.parent

BASELINES_PATH = BACKEND_DIR / "data" / "baselines.json"
if not BASELINES_PATH.exists():
    BASELINES_PATH = PROJECT_ROOT / "data" / "baselines.json"

with BASELINES_PATH.open("r", encoding="utf-8") as file:
    _CALIBRATION = json.load(file)


def get_baselines() -> dict:
    """Return simulator baseline values for each calibrated parameter."""
    return _CALIBRATION["simulator_baselines"]


def get_consent_limits() -> dict:
    """Return legal consent limits used by the compliance engine."""
    return _CALIBRATION["consent_limits"]


def get_correlations() -> dict:
    """Return the calibrated parameter correlation matrix."""
    return _CALIBRATION["correlations"]


def get_cv() -> dict:
    """Return coefficients of variation for calibrated parameters."""
    return _CALIBRATION["coefficients_of_variation"]


def validate_baselines() -> None:
    """Validate the calibration against expected wastewater relationships."""
    baselines = get_baselines()
    correlations = get_correlations()
    cv = get_cv()

    ph_mean = baselines.get("ph", {}).get("mean")
    cod_mean = baselines.get("cod", {}).get("mean")
    bod_mean = baselines.get("bod", {}).get("mean")
    cod_bod_corr = correlations.get("cod", {}).get("bod")
    ph_cv = cv.get("ph")

    failures = []

    if ph_mean is None or not 6.5 <= ph_mean <= 9.0:
        failures.append(f"pH mean must be between 6.5 and 9.0; got {ph_mean}")

    if cod_mean is None or not 200 <= cod_mean <= 500:
        failures.append(f"COD mean must be between 200 and 500; got {cod_mean}")

    if bod_mean is None or cod_mean is None or not bod_mean < cod_mean:
        failures.append(f"BOD mean must be less than COD mean; got BOD={bod_mean}, COD={cod_mean}")

    if cod_bod_corr is None or not cod_bod_corr > 0:
        failures.append(f"COD-BOD correlation must be positive; got {cod_bod_corr}")

    if ph_cv is None or not ph_cv < 0.15:
        failures.append(f"pH coefficient of variation must be less than 0.15; got {ph_cv}")

    if failures:
        raise ValueError("Invalid calibration baselines:\n- " + "\n- ".join(failures))


if __name__ == "__main__":
    baselines = get_baselines()
    limits = get_consent_limits()

    validate_baselines()

    print(f"Loaded calibration from: {BASELINES_PATH}")
    print(f"Parameters: {', '.join(baselines.keys())}")
    print(f"Consent limits: {', '.join(limits.keys())}")
    print("Validation: passed")
