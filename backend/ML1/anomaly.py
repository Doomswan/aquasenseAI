"""
Layer 2: Anomaly Detection — Isolation Forest
Detects unusual multivariate sensor patterns without labelled data.

Trained on UCI Water Treatment Plant baseline distributions or real
historical readings when available.
"""

from __future__ import annotations

import logging
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

<<<<<<< HEAD:Backend/ML1/anomaly.py
from simulator.calibration import get_baselines
=======
from backend.simulator.calibration import get_baselines
>>>>>>> 4614cf521b8516070bebd6b6371fcb957b7e09e8:backend/ML1/anomaly.py

logger = logging.getLogger(__name__)

FEATURE_ORDER = ["ph", "cod", "bod", "tss", "temperature", "toxicity"]

READING_ALIASES = {
    "ph": ("ph",),
    "cod": ("cod", "cod_mg_l"),
    "bod": ("bod", "bod_mg_l"),
    "tss": ("tss", "tss_mg_l"),
    "temperature": ("temperature", "temperature_c"),
    "toxicity": ("toxicity", "toxicity_score"),
}

CALIBRATED_BASELINES = get_baselines()
UCI_BASELINES = {
    param: {
        "mean": CALIBRATED_BASELINES[param]["mean"],
        "std": CALIBRATED_BASELINES[param]["std"],
    }
    for param in FEATURE_ORDER
}

PLAUSIBLE_RANGES = {
    param: (
        float(CALIBRATED_BASELINES[param]["min"]),
        float(CALIBRATED_BASELINES[param]["max"]),
    )
    for param in FEATURE_ORDER
}


class AnomalyDetector:
    """
    Isolation Forest anomaly detector for wastewater sensor readings.

    Usage:
        detector = AnomalyDetector()
        detector.fit_from_uci_simulation()
        result = detector.score_with_details(reading)

    score_with_details() returns:
        {
            "anomaly_score": 0.72,
            "is_anomaly": true,
            "method": "IsolationForest",
            "model_prediction": -1,
            "z_scores": {...},
            "driving_feature": "cod",
            "reason": "COD is significantly outside normal operating range"
        }
    """

    MODEL_PATH = Path(__file__).resolve().parents[1] / "data" / "anomaly_detector.joblib"

    def __init__(self, contamination: float = 0.05, n_estimators: int = 100):
        self.contamination = contamination
        self.n_estimators = n_estimators

        self.model = IsolationForest(
            contamination=contamination,
            n_estimators=n_estimators,
            random_state=42,
            max_samples=256,
        )

        self.scaler = StandardScaler()
        self.is_fitted = False

        self._rolling_buffer: list[list[float]] = []
        self._buffer_max = 500

    # ---------------------------------------------------------------------
    # Training
    # ---------------------------------------------------------------------

    def fit(self, historical_data: np.ndarray | list[list[float]] | None) -> "AnomalyDetector":
        """
        Train on historical sensor readings.

        Args:
            historical_data:
                Shape should be (n_samples, 6), with columns in FEATURE_ORDER:
                [ph, cod, bod, tss, temperature, toxicity]

        Falls back to UCI-style synthetic baseline data if data is missing
        or too small.
        """
        if historical_data is None:
            logger.warning("No historical data supplied. Falling back to UCI simulation.")
            return self.fit_from_uci_simulation()

        historical_data = np.asarray(historical_data, dtype=float)

        if historical_data.ndim != 2 or historical_data.shape[1] != len(FEATURE_ORDER):
            logger.warning(
                "Invalid historical data shape %s. Expected (n_samples, %d). "
                "Falling back to UCI simulation.",
                historical_data.shape,
                len(FEATURE_ORDER),
            )
            return self.fit_from_uci_simulation()

        if len(historical_data) < 20:
            logger.warning(
                "Only %d historical rows supplied. Need at least 20. "
                "Falling back to UCI simulation.",
                len(historical_data),
            )
            return self.fit_from_uci_simulation()

        X = self.scaler.fit_transform(historical_data)
        self.model.fit(X)
        self.is_fitted = True

        logger.info(
            "AnomalyDetector trained on %d samples with contamination=%.2f",
            len(historical_data),
            self.contamination,
        )

        return self

    def fit_from_uci_simulation(self, n_samples: int = 1000) -> "AnomalyDetector":
        """
        Bootstrap training from UCI-calibrated synthetic data when no
        historical CSV is available.

        Useful for hackathon quick-start.
        """
        rng = np.random.default_rng(42)

        data = np.column_stack([
            rng.normal(
                UCI_BASELINES[param]["mean"],
                UCI_BASELINES[param]["std"],
                n_samples,
            )
            for param in FEATURE_ORDER
        ])

        for i, param in enumerate(FEATURE_ORDER):
            min_val, max_val = PLAUSIBLE_RANGES[param]
            data[:, i] = np.clip(data[:, i], min_val, max_val)

        return self.fit(data)

    # ---------------------------------------------------------------------
    # Online refresh buffer
    # ---------------------------------------------------------------------

    def add_to_buffer(self, reading: dict, is_safe: bool = True) -> None:
        """
        Accumulate safe readings for periodic model refresh.

        Important:
            Only add readings that are considered safe/compliant.
            Do not retrain on violation/anomaly data, or the model may learn
            bad behaviour as normal.
        """
        if not is_safe:
            return

        row = self._reading_to_vector(reading)
        self._rolling_buffer.append(row)

        if len(self._rolling_buffer) >= self._buffer_max:
            logger.info("Refreshing anomaly detector from rolling safe buffer.")
            self.fit(np.array(self._rolling_buffer, dtype=float))

            # Keep recent safe readings so future refreshes are not empty.
            self._rolling_buffer = self._rolling_buffer[-100:]

    # ---------------------------------------------------------------------
    # Scoring
    # ---------------------------------------------------------------------

    def score(self, reading: dict) -> float:
        """
        Return anomaly score in [0, 100], where:
            0 = normal
            100 = highly anomalous
        """
        if not self.is_fitted:
            logger.warning("AnomalyDetector.score() called before fit(). Auto-fitting fallback data.")
            self.fit_from_uci_simulation()

        vector = self._reading_to_vector(reading)
        X = self.scaler.transform([vector])

        raw_score = self.model.decision_function(X)[0]

        # IsolationForest decision_function:
        # positive = normal, negative = anomalous.
        #
        # This maps:
        #   normal-ish readings      → around 0.0–0.3
        #   near decision boundary   → around 0.5
        #   strong anomalies         → 0.6+
        anomaly_score = float(np.clip(0.5 - raw_score, 0.0, 1.0))

        return round(anomaly_score * 100, 2)

    def score_with_details(self, reading: dict) -> dict:
        """
        Extended scoring that returns:
        - anomaly score
        - model decision
        - z-scores per feature
        - driving feature
        - human-readable reason
        """
        if not self.is_fitted:
            logger.warning(
                "AnomalyDetector.score_with_details() called before fit(). "
                "Auto-fitting fallback data."
            )
            self.fit_from_uci_simulation()

        vector = self._reading_to_vector(reading)
        X = self.scaler.transform([vector])

        raw_score = self.model.decision_function(X)[0]
        model_prediction = int(self.model.predict(X)[0])  # -1 = anomaly, 1 = normal

        anomaly_score = float(np.clip(0.5 - raw_score, 0.0, 1.0))

        means = self.scaler.mean_
        stds = np.sqrt(self.scaler.var_)

        z_scores = {
            param: round(float((vector[i] - means[i]) / (stds[i] + 1e-9)), 2)
            for i, param in enumerate(FEATURE_ORDER)
        }

        driving_feature = max(z_scores, key=lambda key: abs(z_scores[key]))

        anomaly_score_100 = anomaly_score * 100
        is_anomaly = bool(model_prediction == -1 or anomaly_score_100 > 60)

        reason = self._build_reason(
            z_scores=z_scores,
            driving_feature=driving_feature,
            anomaly_score=anomaly_score_100,
            is_anomaly=is_anomaly,
        )

        return {
            "anomaly_score": round(anomaly_score_100, 2),
            "is_anomaly": is_anomaly,
            "method": "IsolationForest",
            "model_prediction": model_prediction,
            "z_scores": z_scores,
            "driving_feature": driving_feature,
            "reason": reason,
        }

    # ---------------------------------------------------------------------
    # Persistence
    # ---------------------------------------------------------------------

    def save(self, path: Path | None = None) -> None:
        """
        Save fitted model and scaler to disk.
        """
        if not self.is_fitted:
            raise RuntimeError("Cannot save AnomalyDetector before fitting it.")

        path = path or self.MODEL_PATH
        path.parent.mkdir(parents=True, exist_ok=True)

        joblib.dump(
            {
                "model": self.model,
                "scaler": self.scaler,
                "contamination": self.contamination,
                "n_estimators": self.n_estimators,
            },
            path,
        )

        logger.info("AnomalyDetector saved to %s", path)

    @classmethod
    def load(cls, path: Path | None = None) -> "AnomalyDetector":
        """
        Load fitted model and scaler from disk.
        """
        path = path or cls.MODEL_PATH

        if not path.exists():
            raise FileNotFoundError(f"No saved anomaly detector found at {path}")

        payload = joblib.load(path)

        detector = cls(
            contamination=payload.get("contamination", 0.05),
            n_estimators=payload.get("n_estimators", 100),
        )

        detector.model = payload["model"]
        detector.scaler = payload["scaler"]
        detector.is_fitted = True

        logger.info("AnomalyDetector loaded from %s", path)

        return detector

    # ---------------------------------------------------------------------
    # Helpers
    # ---------------------------------------------------------------------

    @staticmethod
    def _safe_float(value, fallback: float) -> float:
        """
        Convert a value to float safely.
        Missing, invalid, or NaN values fall back to baseline.
        """
        try:
            converted = float(value)
            if np.isnan(converted) or np.isinf(converted):
                return fallback
            return converted
        except (TypeError, ValueError):
            return fallback

    @classmethod
    def _reading_to_vector(cls, reading: dict) -> list[float]:
        """
        Convert a reading dict into the model's expected feature vector.

        Missing features default to UCI baseline means.
        """
        vector = []

        for param in FEATURE_ORDER:
            fallback = UCI_BASELINES[param]["mean"]
            raw_value = next(
                (
                    reading.get(key)
                    for key in READING_ALIASES.get(param, (param,))
                    if key in reading
                ),
                fallback,
            )
            value = cls._safe_float(raw_value, fallback)
            vector.append(value)

        return vector

    @staticmethod
    def _build_reason(
        z_scores: dict,
        driving_feature: str,
        anomaly_score: float,
        is_anomaly: bool = False,
    ) -> str:
        """
        Create a simple explanation for alerts and reports.
        """
        if is_anomaly and anomaly_score <= 60:
            return "Combined sensor pattern differs from normal wastewater behaviour"

        if anomaly_score <= 60:
            return "Sensor pattern appears normal"

        z_value = z_scores[driving_feature]
        feature = driving_feature.upper()

        if abs(z_value) >= 3:
            return f"{feature} is extremely unusual compared with the trained baseline"

        if abs(z_value) >= 2:
            return f"{feature} is significantly outside normal operating range"

        return "Combined sensor pattern differs from normal wastewater behaviour"


# Optional quick manual test
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    detector = AnomalyDetector()
    detector.fit_from_uci_simulation()

    normal_reading = {
        "ph": 7.8,
        "cod": 320,
        "bod": 180,
        "tss": 250,
        "temperature": 20,
        "toxicity": 0.15,
    }

    anomalous_reading = {
        "ph": 5.9,
        "cod": 760,
        "bod": 520,
        "tss": 620,
        "temperature": 25,
        "toxicity": 0.7,
    }

    print("Normal:")
    print(detector.score_with_details(normal_reading))

    print("\nAnomalous:")
    print(detector.score_with_details(anomalous_reading))
