import { CONSENT_LIMITS } from "./constants.js";

export function localComplianceCheck(r) {
  /*
   * Defensive client-side compliance check used only when a backend payload is
   * missing or its status field is unrecognised. Mirrors the backend's two-tier
   * VIOLATION/WARNING logic (100% vs 85% of the limit) so the UI never shows a
   * blank compliance state during malformed traffic.
   */
  const violations = [];
  const warnings = [];
  Object.entries(CONSENT_LIMITS).forEach(([p, lim]) => {
    const v = r?.[p];
    if (v == null) return;
    if (lim.max && v > lim.max) violations.push({ parameter: p, value: v, limit: lim.max });
    else if (lim.max && v > lim.max * 0.85) warnings.push({ parameter: p, value: v, threshold: lim.max * 0.85 });
    if (lim.min != null && v < lim.min) violations.push({ parameter: p, value: v, limit: lim.min });
    else if (lim.min != null && v < lim.min * 1.15) warnings.push({ parameter: p, value: v, threshold: lim.min * 1.15 });
  });
  return {
    status: violations.length ? "VIOLATION" : warnings.length ? "WARNING" : "COMPLIANT",
    violations,
    warnings,
  };
}

export function localRiskScore(r) {
  // Normalises each reading as a fraction of its consent limit and returns the mean as a 0–100 integer.
  const scores = [];
  Object.entries(CONSENT_LIMITS).forEach(([p, lim]) => {
    const v = r?.[p];
    if (v == null) return;
    if (lim.max) scores.push(Math.min(1, v / lim.max));
    if (lim.min != null) scores.push(Math.min(1, lim.min / Math.max(v, 0.01)));
  });
  return scores.length ? Math.round(scores.reduce((a, b) => a + b, 0) / scores.length * 100) : 0;
}

export function predictBreach(history, param) {
  /*
   * Linear regression over the last 20 readings of one parameter, extrapolated
   * 20 steps ahead. Returns a prediction only when the slope clears 0.05 and the
   * projection crosses a consent limit; otherwise returns null. Used as a fallback
   * when the backend predictions array is empty or malformed.
   */
  if (history.length < 8) return null;
  const recent = history.slice(-20);
  const n = recent.length;
  const ys = recent.map((r) => r.readings[param]);
  const xMean = (n - 1) / 2;
  const yMean = ys.reduce((a, b) => a + b, 0) / n;
  let num = 0;
  let den = 0;
  for (let i = 0; i < n; i++) {
    num += (i - xMean) * (ys[i] - yMean);
    den += (i - xMean) ** 2;
  }
  if (den === 0) return null;
  const slope = num / den;
  const intercept = yMean - slope * xMean;
  const predicted = slope * (n + 20) + intercept;
  const lim = CONSENT_LIMITS[param];
  // 0.05 slope threshold filters noise; only fire on sustained upward or downward trends.
  if (lim.max && slope > 0.05 && predicted > lim.max) {
    const stepsTo = (lim.max - (slope * (n - 1) + intercept)) / slope;
    return {
      parameter: param,
      predicted: +predicted.toFixed(2),
      limit: lim.max,
      minutesUntil: Math.max(1, Math.round((stepsTo * 3) / 60 * 60)),
      trend: "rising",
      slope,
    };
  }
  if (lim.min != null && slope < -0.05 && predicted < lim.min) {
    const stepsTo = (lim.min - (slope * (n - 1) + intercept)) / slope;
    return {
      parameter: param,
      predicted: +predicted.toFixed(2),
      limit: lim.min,
      minutesUntil: Math.max(1, Math.round((stepsTo * 3) / 60 * 60)),
      trend: "falling",
      slope,
    };
  }
  return null;
}
