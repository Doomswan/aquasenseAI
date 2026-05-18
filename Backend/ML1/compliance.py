"""
Layer 1: Rule-Based Compliance Engine
Checks sensor readings against consent limits.
"""

from Backend.simulator.calibration import get_consent_limits


CONSENT_LIMITS = get_consent_limits()

WARNING_THRESHOLD = 0.85
MIN_WARNING_FACTOR = 1.15

READING_ALIASES = {
    "ph": ("ph",),
    "cod": ("cod", "cod_mg_l"),
    "bod": ("bod", "bod_mg_l"),
    "tss": ("tss", "tss_mg_l"),
    "temperature": ("temperature", "temperature_c"),
    "toxicity": ("toxicity", "toxicity_score"),
}


def _safe_float(value):
    """Convert a value to float, returning None for invalid, NaN, or infinite inputs."""
    try:
        converted = float(value)
    except (TypeError, ValueError):
        return None

    if converted != converted or converted in (float("inf"), float("-inf")):
        return None

    return converted


def _get_reading_value(readings: dict, param: str):
    """Look up a parameter value from the reading dict, resolving any field name aliases."""
    for key in READING_ALIASES.get(param, (param,)):
        if key in readings:
            return _safe_float(readings.get(key))

    return None


def check_compliance(readings: dict) -> dict:
    """
    Check sensor readings against consent limits and return the compliance result.

    Evaluates each parameter against its upper and lower limits. Parameters
    approaching a limit are flagged as WARNING; parameters that have exceeded a
    limit are flagged as VIOLATION. Returns a dict with status, violations list,
    and warnings list.
    """
    violations = []
    warnings = []

    for param, limits in CONSENT_LIMITS.items():
        value = _get_reading_value(readings, param)

        if value is None:
            continue

        max_val = limits.get("max")
        min_val = limits.get("min")
        unit = limits.get("unit", "")

        if max_val is not None:
            if value > max_val:
                violations.append({
                    "parameter": param,
                    "value": round(value, 3),
                    "limit": max_val,
                    "unit": unit,
                    "direction": "above",
                    "severity": "VIOLATION",
                    "overage_pct": round((value - max_val) / max_val * 100, 1),
                    "message": f"{param.upper()} exceeds maximum consent limit",
                })

            elif value > max_val * WARNING_THRESHOLD:
                warnings.append({
                    "parameter": param,
                    "value": round(value, 3),
                    "threshold": round(max_val * WARNING_THRESHOLD, 2),
                    "limit": max_val,
                    "unit": unit,
                    "direction": "above",
                    "severity": "WARNING",
                    "proximity_pct": round(value / max_val * 100, 1),
                    "message": f"{param.upper()} is approaching maximum consent limit",
                })

        if min_val is not None:
            if value < min_val:
                violations.append({
                    "parameter": param,
                    "value": round(value, 3),
                    "limit": min_val,
                    "unit": unit,
                    "direction": "below",
                    "severity": "VIOLATION",
                    "underage_pct": round((min_val - value) / min_val * 100, 1),
                    "message": f"{param.upper()} is below minimum consent limit",
                })

            elif value < min_val * MIN_WARNING_FACTOR:
                warnings.append({
                    "parameter": param,
                    "value": round(value, 3),
                    "threshold": round(min_val * MIN_WARNING_FACTOR, 2),
                    "limit": min_val,
                    "unit": unit,
                    "direction": "below",
                    "severity": "WARNING",
                    "proximity_pct": round(min_val / value * 100, 1),
                    "distance_from_limit": round(value - min_val, 3),
                    "message": f"{param.upper()} is approaching minimum consent limit",
                })

    status = "VIOLATION" if violations else "WARNING" if warnings else "COMPLIANT"

    return {
        "status": status,
        "violations": violations,
        "warnings": warnings,
    }
