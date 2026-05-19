"""Wastewater sensor simulator for AquaSense AI."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

try:
    from .calibration import get_baselines, get_consent_limits, get_correlations
    from .scenarios import AnomalyManager
except ImportError:
    from calibration import get_baselines, get_consent_limits, get_correlations
    from scenarios import AnomalyManager


PARAMETERS = ("ph", "cod", "bod", "tss", "temperature", "toxicity")
ORGANIC_PARAMETERS = ("cod", "bod", "tss")


class WastewaterSimulator:
    """Generate realistic time-series wastewater sensor readings."""

    def __init__(
        self,
        facility_id: str = "FACILITY_001",
        seed: int | None = None,
        sample_interval_seconds: int = 600,
        enable_anomalies: bool = True,
        anomaly_probability: float = 0.015,
        anomaly_manager: AnomalyManager | None = None,
    ):
        self.facility_id = facility_id
        self.sample_interval_seconds = sample_interval_seconds
        self.baselines = get_baselines()
        self.correlations = get_correlations()
        self.consent_limits = get_consent_limits()
        self.rng = np.random.default_rng(seed)
        self.anomaly_manager = anomaly_manager or AnomalyManager(
            auto_inject=enable_anomalies,
            inject_probability=anomaly_probability,
            seed=seed,
        )
        self.t = 0
        self.start_time = datetime.now(timezone.utc).replace(microsecond=0)

        self.state = {}
        for param in PARAMETERS:
            baseline = self.baselines[param]
            mean = baseline["mean"]
            std = baseline["std"]
            initial_value = mean + self.rng.normal(0, std * 0.03)
            self.state[param] = self._clamp(param, initial_value)

    def generate(self) -> dict:
        """Generate one wastewater sensor reading."""
        timestamp = self.start_time + timedelta(seconds=self.t * self.sample_interval_seconds)
        hour = timestamp.hour + timestamp.minute / 60 + timestamp.second / 3600
        diurnal_factor = 1.0 + 0.3 * np.sin(np.pi * (hour - 6) / 12)

        readings = {}
        for param in PARAMETERS:
            baseline = self.baselines[param]
            mean = baseline["mean"]
            std = baseline["std"]

            self.state[param] += self.rng.normal(0, std * 0.015)
            self.state[param] += (mean - self.state[param]) * 0.04

            noise_factor = 0.055 if param == "bod" else 0.08
            value = self.state[param] + self.rng.normal(0, std * noise_factor)
            if param in ORGANIC_PARAMETERS:
                value *= diurnal_factor
            readings[param] = value

        self._apply_relationships(readings)

        readings = self.anomaly_manager.apply(readings)

        formatted = {}
        for param, value in readings.items():
            value = self._clamp(param, value)
            decimals = 3 if param == "toxicity" else 2
            formatted[param] = round(value, decimals)

        self.t += 1

        return {
            "timestamp": timestamp.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "facility_id": self.facility_id,
            "readings": formatted,
            "scenario": self.anomaly_manager.status,
        }

    def trigger_anomaly(self, scenario_type: str) -> None:
        """Manually trigger an anomaly scenario for scripted demos."""
        self.anomaly_manager.trigger(scenario_type)

    def _apply_relationships(self, readings: dict) -> None:
        """
        Adjust readings to reflect real-world correlations between wastewater parameters.

        High COD suppresses pH and raises BOD. High TSS adds further BOD pressure.
        These adjustments keep the simulated data chemically plausible rather than
        treating each parameter as fully independent.
        """
        cod = readings["cod"]
        tss = readings["tss"]
        cod_mean = self.baselines["cod"]["mean"]
        tss_mean = self.baselines["tss"]["mean"]
        cod_corr = max(self.correlations.get("cod", {}).get("bod", 0.47), 0)
        readings["bod"] += (cod - cod_mean) * 0.32 * cod_corr

        if cod > 450:
            spike_strength = min((cod - 450) / 250, 1.0)
            readings["bod"] *= 1.12 + 0.03 * spike_strength
            readings["ph"] -= 0.2 + 0.1 * spike_strength

        if tss > tss_mean:
            tss_corr = self.correlations.get("tss", {}).get("bod", 0.69)
            readings["bod"] += (tss - tss_mean) * 0.08 * max(tss_corr, 0)

        organic_pressure = (
            (readings["cod"] - cod_mean) / max(self.baselines["cod"]["std"], 1)
            + (readings["bod"] - self.baselines["bod"]["mean"]) / max(self.baselines["bod"]["std"], 1)
            + (readings["tss"] - tss_mean) / max(self.baselines["tss"]["std"], 1)
        ) / 3
        if organic_pressure > 0:
            ph_corr = abs(self.correlations.get("ph", {}).get("cod", -0.18))
            readings["ph"] -= min(0.25, organic_pressure * ph_corr * 0.12)

    def _clamp(self, param: str, value: float) -> float:
        """Clamp a parameter value to its calibrated min/max range."""
        baseline = self.baselines[param]
        return float(np.clip(value, baseline["min"], baseline["max"]))


def _reading_values(readings: list[dict], param: str) -> np.ndarray:
    """Extract all values for a single parameter from a list of reading dicts."""
    return np.array([reading["readings"][param] for reading in readings], dtype=float)


def _main() -> None:
    simulator = WastewaterSimulator(facility_id="FACILITY_001", seed=42)
    readings = [simulator.generate() for _ in range(500)]

    print(json.dumps(readings[:5], indent=2))

    print("\nSummary statistics:")
    stats = {}
    for param in PARAMETERS:
        values = _reading_values(readings, param)
        stats[param] = {
            "mean": float(np.mean(values)),
            "std": float(np.std(values)),
            "min": float(np.min(values)),
            "max": float(np.max(values)),
        }
        print(
            f"{param}: mean={stats[param]['mean']:.3f}, "
            f"std={stats[param]['std']:.3f}, "
            f"min={stats[param]['min']:.3f}, "
            f"max={stats[param]['max']:.3f}"
        )

    cod_values = _reading_values(readings, "cod")
    bod_values = _reading_values(readings, "bod")
    cod_bod_corr = float(np.corrcoef(cod_values, bod_values)[0, 1])
    print(f"\nCOD-BOD Pearson correlation: {cod_bod_corr:.3f}")

    baselines = get_baselines()
    checks = {
        "pH mean is between 7.0 and 8.5": 7.0 <= stats["ph"]["mean"] <= 8.5,
        "COD mean is between 250 and 400": 250 <= stats["cod"]["mean"] <= 400,
        "BOD mean is between 130 and 230": 130 <= stats["bod"]["mean"] <= 230,
        "BOD mean < COD mean": stats["bod"]["mean"] < stats["cod"]["mean"],
        "COD-BOD correlation > 0.2": cod_bod_corr > 0.2,
        "No values outside clamped min/max": all(
            baselines[param]["min"] <= stats[param]["min"]
            and stats[param]["max"] <= baselines[param]["max"]
            for param in PARAMETERS
        ),
    }

    print("\nChecks:")
    for label, passed in checks.items():
        print(f"{'PASS' if passed else 'FAIL'}: {label}")

    output_path = Path(__file__).resolve().parents[1] / "data" / "simulated_500.json"
    output_path.parent.mkdir(exist_ok=True)
    with output_path.open("w", encoding="utf-8") as file:
        json.dump(readings, file, indent=2)
    print(f"\nSaved {output_path}")


if __name__ == "__main__":
    _main()
