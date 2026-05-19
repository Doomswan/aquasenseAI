"""Anomaly injection scenarios for AquaSense AI.

Integration note:
# In generator.py generate() method, after computing raw readings:
# if self.anomaly_manager:
#     readings = self.anomaly_manager.apply(readings)
"""

from dataclasses import dataclass

import numpy as np

try:
    from .calibration import get_baselines
except ImportError:
    from calibration import get_baselines


SCENARIO_TYPES = ("sudden_dump", "gradual_leak", "sensor_drift")


@dataclass(frozen=True)
class ScenarioSpec:
    duration_range: tuple[int, int]
    recovery_range: tuple[int, int]
    affected_parameters: tuple[str, ...]


SCENARIOS = {
    "sudden_dump": ScenarioSpec(
        duration_range=(3, 6),
        recovery_range=(2, 3),
        affected_parameters=("cod", "bod", "tss", "ph", "toxicity"),
    ),
    "gradual_leak": ScenarioSpec(
        duration_range=(15, 25),
        recovery_range=(8, 10),
        affected_parameters=("cod", "bod", "ph", "tss"),
    ),
    "sensor_drift": ScenarioSpec(
        duration_range=(12, 20),
        recovery_range=(5, 7),
        affected_parameters=(),
    ),
}


class AnomalyManager:
    """Manage anomaly activation, duration, effects, and recovery."""

    def __init__(
        self,
        auto_inject: bool = True,
        inject_probability: float = 0.015,
        seed: int | None = None,
    ):
        self.auto_inject = auto_inject
        self.inject_probability = inject_probability
        self.baselines = get_baselines()
        self.rng = np.random.default_rng(seed)

        self._active_scenario = None
        self._ticks_elapsed = 0
        self._total_duration = 0
        self._recovery_ticks = 0
        self._scenario_params = {}

    @property
    def is_active(self) -> bool:
        return self._active_scenario is not None

    @property
    def active_type(self) -> str | None:
        return self._active_scenario

    @property
    def ticks_remaining(self) -> int:
        if not self.is_active:
            return 0
        total = self._total_duration + self._recovery_ticks
        return max(total - self._ticks_elapsed, 0)

    @property
    def status(self) -> dict:
        if not self.is_active:
            return {
                "is_active": False,
                "type": None,
                "ticks_elapsed": 0,
                "ticks_remaining": 0,
                "progress": 0.0,
                "affected_parameters": [],
            }

        affected = list(SCENARIOS[self._active_scenario].affected_parameters)
        if self._active_scenario == "sensor_drift":
            affected = [self._scenario_params["parameter"]]

        progress = min(self._ticks_elapsed / max(self._total_duration, 1), 1.0)
        return {
            "is_active": True,
            "type": self._active_scenario,
            "ticks_elapsed": self._ticks_elapsed,
            "ticks_remaining": self.ticks_remaining,
            "progress": round(progress, 3),
            "affected_parameters": affected,
        }

    def trigger(self, scenario_type: str) -> None:
        """Manually activate an anomaly type if no anomaly is active."""
        if self.is_active:
            return
        if scenario_type not in SCENARIOS:
            raise ValueError(f"Unknown scenario type: {scenario_type}")

        spec = SCENARIOS[scenario_type]
        self._active_scenario = scenario_type
        self._ticks_elapsed = 0
        self._total_duration = int(self.rng.integers(spec.duration_range[0], spec.duration_range[1] + 1))
        self._recovery_ticks = int(self.rng.integers(spec.recovery_range[0], spec.recovery_range[1] + 1))
        self._scenario_params = self._build_scenario_params(scenario_type)

    def apply(self, readings: dict) -> dict:
        """Return readings modified by the active anomaly, if any."""
        if not self.is_active:
            if self.auto_inject and self.rng.random() < self.inject_probability:
                self.trigger(str(self.rng.choice(SCENARIO_TYPES)))
            else:
                return dict(readings)

        modified = dict(readings)

        if self._ticks_elapsed < self._total_duration:
            progress = self._ticks_elapsed / max(self._total_duration - 1, 1)
            intensity = self._main_intensity(progress)
            self._apply_effects(modified, intensity, progress)
        elif self._ticks_elapsed < self._total_duration + self._recovery_ticks:
            recovery_elapsed = self._ticks_elapsed - self._total_duration
            decay = 1.0 - ((recovery_elapsed + 1) / max(self._recovery_ticks, 1))
            self._apply_effects(modified, max(decay, 0.0), 1.0)
        else:
            self._reset()
            return modified

        self._ticks_elapsed += 1
        return modified

    def _build_scenario_params(self, scenario_type: str) -> dict:
        """
        Generate randomised effect parameters for the chosen scenario type.

        Each scenario uses different parameters: sudden_dump uses multipliers and jumps,
        gradual_leak uses per-tick increments, and sensor_drift picks one parameter
        and a drift direction and rate.
        """
        if scenario_type == "sudden_dump":
            return {
                "cod_multiplier": float(self.rng.uniform(1.8, 2.2)),
                "bod_multiplier": float(self.rng.uniform(1.5, 1.8)),
                "tss_multiplier": float(self.rng.uniform(1.4, 1.6)),
                "ph_drop": float(self.rng.uniform(1.0, 1.5)),
                "toxicity_jump": float(self.rng.uniform(0.2, 0.35)),
            }

        if scenario_type == "gradual_leak":
            return {
                "cod_per_tick": float(self.rng.uniform(5, 10)),
                "bod_per_tick": float(self.rng.uniform(3, 6)),
                "ph_per_tick": float(self.rng.uniform(0.03, 0.06)),
                "tss_per_tick": float(self.rng.uniform(3, 5)),
            }

        parameter = str(self.rng.choice(("temperature", "tss", "ph")))
        return {
            "parameter": parameter,
            "direction": int(self.rng.choice((-1, 1))),
            "rate": float(self.rng.uniform(0.005, 0.015)),
        }

    def _main_intensity(self, progress: float) -> float:
        """Return the effect intensity for the current tick based on scenario type and progress."""
        if self._active_scenario == "gradual_leak":
            return progress
        if self._active_scenario == "sensor_drift":
            return progress
        return 1.0

    def _apply_effects(self, readings: dict, intensity: float, progress: float) -> None:
        """Dispatch to the correct effect handler for the active scenario type."""
        if self._active_scenario == "sudden_dump":
            self._apply_sudden_dump(readings, intensity)
        elif self._active_scenario == "gradual_leak":
            self._apply_gradual_leak(readings, intensity)
        elif self._active_scenario == "sensor_drift":
            self._apply_sensor_drift(readings, intensity)

    def _apply_sudden_dump(self, readings: dict, intensity: float) -> None:
        """Spike COD, BOD, TSS, and toxicity while dropping pH to simulate an industrial discharge event."""
        params = self._scenario_params
        readings["cod"] *= 1 + ((params["cod_multiplier"] - 1) * intensity)
        readings["bod"] *= 1 + ((params["bod_multiplier"] - 1) * intensity)
        readings["tss"] *= 1 + ((params["tss_multiplier"] - 1) * intensity)
        readings["ph"] -= params["ph_drop"] * intensity
        readings["toxicity"] += params["toxicity_jump"] * intensity

    def _apply_gradual_leak(self, readings: dict, intensity: float) -> None:
        """Incrementally raise COD, BOD, and TSS while lowering pH to simulate a slow contamination event."""
        params = self._scenario_params
        effective_tick = self._total_duration * intensity
        readings["cod"] += params["cod_per_tick"] * effective_tick
        readings["bod"] += params["bod_per_tick"] * effective_tick
        readings["ph"] -= params["ph_per_tick"] * effective_tick
        readings["tss"] += params["tss_per_tick"] * effective_tick

    def _apply_sensor_drift(self, readings: dict, intensity: float) -> None:
        """Gradually shift a single parameter in one direction to simulate a drifting or miscalibrated sensor."""
        params = self._scenario_params
        parameter = params["parameter"]
        multiplier = 1 + params["direction"] * params["rate"] * self._total_duration * intensity
        readings[parameter] *= multiplier

    def _reset(self) -> None:
        """Clear all scenario state after a scenario completes its recovery phase."""
        self._active_scenario = None
        self._ticks_elapsed = 0
        self._total_duration = 0
        self._recovery_ticks = 0
        self._scenario_params = {}


def _mean_readings(readings: list[dict]) -> dict:
    """Return the mean value for each parameter across a list of reading dicts."""
    params = readings[0].keys()
    return {param: float(np.mean([reading[param] for reading in readings])) for param in params}


def _within_percent(values: dict, baseline: dict, percent: float, excluded: set[str] | None = None) -> bool:
    """Return True if all values are within the given percentage of their baseline, skipping excluded keys."""
    excluded = excluded or set()
    for param, baseline_value in baseline.items():
        if param in excluded:
            continue
        if baseline_value == 0:
            continue
        if abs(values[param] - baseline_value) / abs(baseline_value) > percent:
            return False
    return True


def _run_self_test() -> None:
    try:
        from .generator import WastewaterSimulator
    except ImportError:
        from generator import WastewaterSimulator

    results = {}

    for scenario_type in SCENARIO_TYPES:
        simulator = WastewaterSimulator(seed=42)
        manager = AnomalyManager(auto_inject=False, seed=42)

        normal_before = [simulator.generate()["readings"] for _ in range(10)]
        baseline = _mean_readings(normal_before)
        print(f"\n=== {scenario_type} ===")
        print(f"Baseline mean: {baseline}")

        manager.trigger(scenario_type)
        main_duration = manager._total_duration
        drift_parameter = manager._scenario_params.get("parameter")
        anomaly_readings = []
        while manager.is_active:
            raw = simulator.generate()["readings"]
            modified = manager.apply(raw)
            anomaly_readings.append(modified)
            status = manager.status
            print(
                f"tick={status['ticks_elapsed']:02d} "
                f"type={status['type']} "
                f"remaining={status['ticks_remaining']:02d} "
                f"ph={modified['ph']:.2f} "
                f"cod={modified['cod']:.1f} "
                f"bod={modified['bod']:.1f} "
                f"tss={modified['tss']:.1f} "
                f"temp={modified['temperature']:.2f} "
                f"tox={modified['toxicity']:.3f}"
            )

        normal_after = [simulator.generate()["readings"] for _ in range(10)]
        after = _mean_readings(normal_after)
        print(f"Post-recovery mean: {after}")

        if scenario_type == "sudden_dump":
            cod_peak = max(reading["cod"] for reading in anomaly_readings)
            results["sudden_dump_cod_peak"] = cod_peak > 1.5 * baseline["cod"]

        if scenario_type == "gradual_leak":
            leak_readings = anomaly_readings[:main_duration]
            cod_values = [reading["cod"] for reading in leak_readings]
            gradual = all(
                cod_values[index] <= cod_values[index - 1] * 1.2
                for index in range(1, len(cod_values))
            )
            results["gradual_leak_ramp"] = cod_values[-1] > cod_values[0] and gradual

        if scenario_type == "sensor_drift":
            peak_deltas = {
                param: max(abs(reading[param] - baseline[param]) / abs(baseline[param]) for reading in anomaly_readings)
                for param in baseline
            }
            significant = [param for param, delta in peak_deltas.items() if delta > 0.1]
            results["sensor_drift_single_parameter"] = significant == [drift_parameter]

        results[f"{scenario_type}_recovery"] = _within_percent(after, baseline, 0.15)

    print("\nSelf-test summary:")
    for name, passed in results.items():
        print(f"{'PASS' if passed else 'FAIL'}: {name}")


if __name__ == "__main__":
    _run_self_test()
