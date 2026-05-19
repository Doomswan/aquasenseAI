"""
Layer 3: Predictive Breach Detection — Sliding-Window Linear Regression

Maintains rolling sensor buffers and predicts whether wastewater parameters
will breach consent limits within the next 30–60 minutes.
"""

from __future__ import annotations

import logging
import time
from collections import deque
from datetime import datetime
from typing import Any

import numpy as np
from sklearn.linear_model import LinearRegression

try:
    from .compliance import CONSENT_LIMITS, WARNING_THRESHOLD, MIN_WARNING_FACTOR
except ImportError:
    from compliance import CONSENT_LIMITS

    WARNING_THRESHOLD = 0.87
    MIN_WARNING_FACTOR = 1.13


logger = logging.getLogger(__name__)

PARAMETERS = ["ph", "cod", "bod", "tss", "temperature", "toxicity"]

READING_ALIASES = {
    "ph": ("ph",),
    "cod": ("cod", "cod_mg_l"),
    "bod": ("bod", "bod_mg_l"),
    "tss": ("tss", "tss_mg_l"),
    "temperature": ("temperature", "temperature_c"),
    "toxicity": ("toxicity", "toxicity_score"),
}

# Minimum slope per minute before we treat a trend as meaningful.
# This avoids tiny noisy slopes causing fake long-range predictions.
MIN_SLOPE_PER_MINUTE = {
    "ph": 0.005,
    "cod": 0.1,
    "bod": 0.1,
    "tss": 0.1,
    "temperature": 0.01,
    "toxicity": 0.001,
}


class BreachPredictor:
    """
    Sliding-window linear regression predictor.

    Usage:
        predictor = BreachPredictor(window_size=40, horizon_minutes=60)

        predictor.add_reading(time.time(), {
            "ph": 7.2,
            "cod": 380,
            "bod": 210,
            "tss": 290,
            "temperature": 18.4,
            "toxicity": 0.12
        })

        predictions = predictor.predict_breaches()
        risk_score = predictor.get_risk_score()
        summary = predictor.get_parameter_summary()
    """

    def __init__(
        self,
        window_size: int = 40,
        horizon_minutes: int = 60,
        min_confidence: float = 0.35,
    ):
        self.window_size = window_size
        self.horizon_minutes = horizon_minutes
        self.min_confidence = min_confidence

        self.buffers: dict[str, deque[tuple[float, float]]] = {
            param: deque(maxlen=window_size) for param in PARAMETERS
        }

    # ------------------------------------------------------------------
    # Data ingestion
    # ------------------------------------------------------------------

    def add_reading(self, timestamp: float | str | None, readings: dict) -> None:
        """
        Add one sensor reading to the predictor buffers.

        Args:
            timestamp:
                Unix timestamp, ISO timestamp string, or None.
            readings:
                Dict containing sensor values.
        """
        ts = self._parse_timestamp(timestamp)

        for param in PARAMETERS:
            value = self._get_reading_value(readings, param)

            if value is None:
                continue

            safe_value = self._safe_float(value)

            if safe_value is None:
                logger.warning("Skipping invalid value for %s: %r", param, value)
                continue

            self.buffers[param].append((ts, safe_value))

    def add_payload(self, payload: dict) -> None:
        """
        Convenience method for full backend payloads.

        Accepts:
            {
                "timestamp": "...",
                "readings": {...}
            }
        """
        timestamp = payload.get("timestamp")
        readings = payload.get("readings", payload)
        self.add_reading(timestamp, readings)

    # ------------------------------------------------------------------
    # Prediction
    # ------------------------------------------------------------------

    def predict_breaches(self, min_points: int = 10) -> list[dict]:
        """
        Predict which parameters may breach within the forecast horizon.

        Returns:
            List of prediction dicts sorted by urgency.
        """
        predictions = []

        for param, buffer in self.buffers.items():
            if len(buffer) < min_points:
                continue

            prediction = self._predict_param(param, buffer)

            if prediction:
                predictions.append(prediction)

        predictions.sort(
            key=lambda item: item["minutes_until_breach"]
            if item.get("minutes_until_breach") is not None
            else 9999
        )

        return predictions

    def _predict_param(self, param: str, buffer: deque[tuple[float, float]]) -> dict | None:
        """
        Fits a linear regression over the rolling buffer and checks if the trend will breach a consent limit.

        Returns a prediction dict if a breach is current or forecast within the horizon, otherwise None.
        """
        raw_times = np.array([timestamp for timestamp, _ in buffer], dtype=float)
        values = np.array([value for _, value in buffer], dtype=float)

        if len(values) < 2:
            return None

        # Use elapsed minutes instead of raw Unix timestamps.
        # This avoids numerical instability in LinearRegression.
        elapsed_minutes = ((raw_times - raw_times[0]) / 60).reshape(-1, 1)

        model = LinearRegression()
        model.fit(elapsed_minutes, values)

        slope_per_minute = float(model.coef_[0])
        intercept = float(model.intercept_)
        confidence = max(0.0, float(model.score(elapsed_minutes, values)))

        current_time_minute = float(elapsed_minutes[-1][0])
        future_time_minute = current_time_minute + self.horizon_minutes

        current_value = float(values[-1])
        projected_value = float(model.predict([[future_time_minute]])[0])

        limits = CONSENT_LIMITS.get(param, {})
        max_limit = limits.get("max")
        min_limit = limits.get("min")

        # If already breaching, return immediately.
        if max_limit is not None and current_value > max_limit:
            return self._prediction_result(
                param=param,
                current_value=current_value,
                projected_value=projected_value,
                limit=max_limit,
                direction="above",
                minutes_until_breach=0.0,
                slope_per_minute=slope_per_minute,
                confidence=confidence,
                breach_type="current",
            )

        if min_limit is not None and current_value < min_limit:
            return self._prediction_result(
                param=param,
                current_value=current_value,
                projected_value=projected_value,
                limit=min_limit,
                direction="below",
                minutes_until_breach=0.0,
                slope_per_minute=slope_per_minute,
                confidence=confidence,
                breach_type="current",
            )

        # Do not trust noisy regression lines.
        if confidence < self.min_confidence:
            return None

        min_slope = MIN_SLOPE_PER_MINUTE.get(param, 0.001)

        if abs(slope_per_minute) < min_slope:
            return None

        # Upper-limit prediction.
        if max_limit is not None and slope_per_minute > 0 and projected_value > max_limit:
            cross_time_minute = (max_limit - intercept) / slope_per_minute
            minutes_until_breach = max(0.0, cross_time_minute - current_time_minute)

            if minutes_until_breach <= self.horizon_minutes:
                return self._prediction_result(
                    param=param,
                    current_value=current_value,
                    projected_value=projected_value,
                    limit=max_limit,
                    direction="above",
                    minutes_until_breach=minutes_until_breach,
                    slope_per_minute=slope_per_minute,
                    confidence=confidence,
                    breach_type="predicted",
                )

        # Lower-limit prediction.
        if min_limit is not None and slope_per_minute < 0 and projected_value < min_limit:
            cross_time_minute = (min_limit - intercept) / slope_per_minute
            minutes_until_breach = max(0.0, cross_time_minute - current_time_minute)

            if minutes_until_breach <= self.horizon_minutes:
                return self._prediction_result(
                    param=param,
                    current_value=current_value,
                    projected_value=projected_value,
                    limit=min_limit,
                    direction="below",
                    minutes_until_breach=minutes_until_breach,
                    slope_per_minute=slope_per_minute,
                    confidence=confidence,
                    breach_type="predicted",
                )

        return None

    def _prediction_result(
        self,
        param: str,
        current_value: float,
        projected_value: float,
        limit: float,
        direction: str,
        minutes_until_breach: float,
        slope_per_minute: float,
        confidence: float,
        breach_type: str,
    ) -> dict:
        """Assemble the standardised prediction result dict with urgency level and human-readable message."""
        trend = "rising" if slope_per_minute > 0 else "falling" if slope_per_minute < 0 else "stable"

        if minutes_until_breach <= 20:
            urgency = "HIGH"
        elif minutes_until_breach <= 45:
            urgency = "MEDIUM"
        else:
            urgency = "LOW"

        action = "exceed" if direction == "above" else "fall below"

        if breach_type == "current":
            message = f"{param.upper()} is already {direction} its consent limit of {limit}."
        else:
            message = (
                f"{param.upper()} predicted to {action} {limit} "
                f"in {round(minutes_until_breach, 1)} minutes."
            )

        return {
            "parameter": param,
            "current_value": round(current_value, 3),
            "projected_value": round(projected_value, 2),
            "limit": limit,
            "direction": direction,
            "minutes_until_breach": round(minutes_until_breach, 1),
            "slope_per_minute": round(slope_per_minute, 4),
            "confidence": round(confidence, 2),
            "trend": trend,
            "urgency": urgency,
            "breach_type": breach_type,
            "message": message,
        }

    # ------------------------------------------------------------------
    # Risk score
    # ------------------------------------------------------------------

    def get_risk_score(self) -> float:
        """
        Composite risk score from 0–100.

        Combines:
        - current proximity to limits
        - trend direction toward limits
        - active/predicted breach bonus
        """
        parameter_scores = []

        for param, buffer in self.buffers.items():
            if not buffer:
                continue

            current_value = buffer[-1][1]
            proximity_score = self._proximity_score(param, current_value)
            trend_score = self._trend_score(param, buffer)

            combined = proximity_score * 0.7 + trend_score * 0.3
            parameter_scores.append(combined)

        if not parameter_scores:
            return 0.0

        base_score = float(np.mean(parameter_scores)) * 100

        predictions = self.predict_breaches()

        if predictions:
            soonest = min(item["minutes_until_breach"] for item in predictions)

            if soonest <= 10:
                base_score += 25
            elif soonest <= 30:
                base_score += 18
            elif soonest <= 60:
                base_score += 10

        return round(min(100.0, max(0.0, base_score)), 1)

    def _proximity_score(self, param: str, current_value: float) -> float:
        """
        Returns 0–1 based on how close the current value is to a consent limit.
        """
        limits = CONSENT_LIMITS.get(param, {})
        max_limit = limits.get("max")
        min_limit = limits.get("min")

        # Special handling for pH because it has both lower and upper limits.
        if min_limit is not None and max_limit is not None:
            if current_value <= min_limit or current_value >= max_limit:
                return 1.0

            lower_warning = min_limit * MIN_WARNING_FACTOR
            upper_warning = max_limit * WARNING_THRESHOLD

            if current_value < lower_warning:
                return 0.5 + ((lower_warning - current_value) / (lower_warning - min_limit)) * 0.5

            if current_value > upper_warning:
                return 0.5 + ((current_value - upper_warning) / (max_limit - upper_warning)) * 0.5

            # Healthy middle of the pH range.
            return 0.15

        # Upper-limit only parameters such as COD, BOD, TSS.
        if max_limit is not None:
            ratio = current_value / max_limit

            if ratio >= 1:
                return 1.0

            if ratio >= WARNING_THRESHOLD:
                return 0.5 + ((ratio - WARNING_THRESHOLD) / (1 - WARNING_THRESHOLD)) * 0.5

            return min(0.5, ratio * 0.5 / WARNING_THRESHOLD)

        # Lower-limit only parameters, if ever added later.
        if min_limit is not None and current_value > 0:
            ratio = min_limit / current_value

            if ratio >= 1:
                return 1.0

            return min(1.0, ratio)

        return 0.0

    def _trend_score(self, param: str, buffer: deque[tuple[float, float]]) -> float:
        """
        Returns 0–1 based on whether the parameter is trending toward a limit.
        """
        if len(buffer) < 5:
            return 0.0

        recent = list(buffer)[-5:]
        start_time, start_value = recent[0]
        end_time, end_value = recent[-1]

        elapsed_seconds = end_time - start_time

        if elapsed_seconds <= 0:
            return 0.0

        slope_per_minute = ((end_value - start_value) / elapsed_seconds) * 60

        limits = CONSENT_LIMITS.get(param, {})
        max_limit = limits.get("max")
        min_limit = limits.get("min")

        if max_limit is not None and slope_per_minute > 0:
            projected_change = slope_per_minute * self.horizon_minutes
            return min(1.0, max(0.0, projected_change / max_limit))

        if min_limit is not None and slope_per_minute < 0:
            if max_limit is not None:
                scale = max_limit - min_limit
            else:
                scale = min_limit

            projected_change = abs(slope_per_minute) * self.horizon_minutes
            return min(1.0, max(0.0, projected_change / scale))

        return 0.0

    # ------------------------------------------------------------------
    # Parameter summaries
    # ------------------------------------------------------------------

    def get_parameter_summary(self) -> dict:
        """
        Return current value, trend, slope, headroom, and buffer size per parameter.
        """
        summary = {}

        for param, buffer in self.buffers.items():
            if not buffer:
                summary[param] = {"status": "no_data"}
                continue

            current_value = buffer[-1][1]
            slope_per_minute = self._recent_slope_per_minute(buffer)

            if slope_per_minute > MIN_SLOPE_PER_MINUTE.get(param, 0.001):
                trend = "rising"
            elif slope_per_minute < -MIN_SLOPE_PER_MINUTE.get(param, 0.001):
                trend = "falling"
            else:
                trend = "stable"

            limits = CONSENT_LIMITS.get(param, {})
            max_limit = limits.get("max")
            min_limit = limits.get("min")

            upper_headroom_pct = None
            lower_headroom_pct = None

            if max_limit is not None:
                upper_headroom_pct = round((max_limit - current_value) / max_limit * 100, 1)

            if min_limit is not None and current_value != 0:
                lower_headroom_pct = round((current_value - min_limit) / min_limit * 100, 1)

            summary[param] = {
                "current": round(current_value, 3),
                "trend": trend,
                "slope_per_minute": round(slope_per_minute, 4),
                "upper_headroom_pct": upper_headroom_pct,
                "lower_headroom_pct": lower_headroom_pct,
                "buffer_size": len(buffer),
            }

        return summary

    def _recent_slope_per_minute(self, buffer: deque[tuple[float, float]], points: int = 5) -> float:
        """Calculate the average rate of change per minute over the most recent readings in the buffer."""
        if len(buffer) < 2:
            return 0.0

        recent = list(buffer)[-points:]

        start_time, start_value = recent[0]
        end_time, end_value = recent[-1]

        elapsed_seconds = end_time - start_time

        if elapsed_seconds <= 0:
            return 0.0

        return ((end_value - start_value) / elapsed_seconds) * 60

    # ------------------------------------------------------------------
    # Utility
    # ------------------------------------------------------------------

    def reset(self) -> None:
        """
        Clear all buffers, for example after switching facility or scenario.
        """
        for buffer in self.buffers.values():
            buffer.clear()

    @staticmethod
    def _safe_float(value: Any) -> float | None:
        try:
            converted = float(value)

            if not np.isfinite(converted):
                return None

            return converted

        except (TypeError, ValueError):
            return None

    @staticmethod
    def _get_reading_value(readings: dict, param: str) -> Any:
        for key in READING_ALIASES.get(param, (param,)):
            if key in readings:
                return readings.get(key)

        return None

    @staticmethod
    def _parse_timestamp(timestamp: float | str | None) -> float:
        if timestamp is None:
            return time.time()

        if isinstance(timestamp, (int, float)):
            return float(timestamp)

        if isinstance(timestamp, str):
            try:
                clean = timestamp.replace("Z", "+00:00")
                return datetime.fromisoformat(clean).timestamp()
            except ValueError:
                logger.warning("Invalid timestamp %r. Falling back to current time.", timestamp)
                return time.time()

        return time.time()


# Optional manual test
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    predictor = BreachPredictor(window_size=40, horizon_minutes=60)

    now = time.time()

    # Simulate COD rising toward breach.
    for i in range(15):
        predictor.add_reading(
            now + i * 180,  # every 3 minutes
            {
                "ph": 7.5,
                "cod": 300 + i * 18,
                "bod": 180 + i * 9,
                "tss": 250 + i * 6,
                "temperature": 20,
                "toxicity": 0.15,
            },
        )

    print("Predictions:")
    print(predictor.predict_breaches())

    print("\nRisk score:")
    print(predictor.get_risk_score())

    print("\nSummary:")
    print(predictor.get_parameter_summary())
