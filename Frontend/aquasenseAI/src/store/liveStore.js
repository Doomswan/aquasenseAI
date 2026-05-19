import { useSyncExternalStore } from "react";

import { CONSENT_LIMITS, HISTORY_LIMIT } from "../lib/constants.js";
import { formatClockTime } from "../lib/format.js";
import { localComplianceCheck, localRiskScore, predictBreach } from "../lib/fallbacks.js";
import { VALID_STATUSES, validateReadings } from "../lib/validate.js";

/*
 * Module-level store for the hot-path live data: reading history, derived
 * compliance, predictions, risk and anomaly scores, scenario status, and
 * websocket connection mode. Components subscribe via useLive(selector) and
 * only re-render when their slice changes — avoiding the cascade re-render
 * that a single Context provider would cause every 3 seconds.
 */
const initialState = {
  history: [],
  latestCompliance: { status: "COMPLIANT", violations: [], warnings: [] },
  predictions: {},
  riskScore: 0,
  anomalyScore: 0,
  totalReadings: 0,
  connectionMode: "connecting",
  scenarioStatus: { is_active: false, type: null },
};

let state = initialState;
let lastReadings = null;
let lastAnomalyScore = 0;
const listeners = new Set();

function emit() {
  for (const listener of listeners) listener();
}

export function subscribe(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function getSnapshot() {
  return state;
}

export function pushReading(rawPayload) {
  /*
   * Apply one backend payload to the store.
   *
   * Validates each reading field, substituting the previous tick's value for any
   * malformed numeric so a single bad field never blanks a chart. Trusts backend
   * compliance / predictions / scores when their shapes look sound; otherwise
   * falls back to local computation defensively. Returns the validated payload
   * and the stale-field list so the caller can surface degraded-data alerts.
   */
  const payload = { ...rawPayload };
  payload._localTime = formatClockTime(new Date());

  const { clean, stale } = validateReadings(payload.readings, lastReadings);
  payload.readings = clean;
  payload._staleFields = stale;
  lastReadings = clean;

  const history = [...state.history, payload].slice(-HISTORY_LIMIT);

  const backendCompliance = payload.compliance;
  const compliance = backendCompliance && VALID_STATUSES.has(backendCompliance.status)
    ? backendCompliance
    : localComplianceCheck(clean);

  let predictions = {};
  if (Array.isArray(payload.predictions) && payload.predictions.length > 0) {
    payload.predictions.forEach((p) => {
      if (p?.parameter) predictions[p.parameter] = p;
    });
  } else {
    Object.keys(CONSENT_LIMITS).forEach((param) => {
      const pred = predictBreach(history, param);
      if (pred) predictions[param] = pred;
    });
  }

  const riskScore = Number.isFinite(payload.risk_score)
    ? Math.round(payload.risk_score)
    : localRiskScore(clean);

  // Backend emits `anomaly_score`; legacy/simulator payloads used `score`. Accept either.
  const rawAnomaly = payload.anomaly?.anomaly_score ?? payload.anomaly?.score;
  const anomalyScore = Number.isFinite(rawAnomaly) ? Math.round(rawAnomaly) : lastAnomalyScore;
  lastAnomalyScore = anomalyScore;

  state = {
    ...state,
    history,
    latestCompliance: compliance,
    predictions,
    riskScore,
    anomalyScore,
    totalReadings: state.totalReadings + 1,
    scenarioStatus: payload.scenario_status || state.scenarioStatus,
  };
  emit();

  return { payload, stale };
}

export function setConnectionMode(mode) {
  // Returns true when the mode actually changed so callers can gate "reconnected" toasts.
  if (state.connectionMode === mode) return false;
  state = { ...state, connectionMode: mode };
  emit();
  return true;
}

export function setScenarioStatus(scenarioStatus) {
  state = { ...state, scenarioStatus };
  emit();
}

export function useLive(selector) {
  /*
   * Subscribe to a derived slice of live state. Selectors should return a
   * referentially stable value when their dependencies haven't changed —
   * primitives, or the same array/object instance from the store — so
   * useSyncExternalStore's default Object.is comparison can short-circuit
   * re-renders.
   */
  return useSyncExternalStore(subscribe, () => selector(state));
}
