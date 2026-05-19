import { useState, useEffect, useCallback, useRef } from "react";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  ResponsiveContainer,
  ReferenceLine,
  Tooltip,
} from "recharts";

/* ───────────────────────────────────────────────
   CONSENT LIMITS  (Section 82, Water Industry Act)
   ─────────────────────────────────────────────── */
const CONSENT_LIMITS = {
  ph: { min: 6.0, max: 10.0, unit: "", label: "pH" },
  cod: { min: null, max: 500, unit: "mg/L", label: "COD" },
  bod: { min: null, max: 350, unit: "mg/L", label: "BOD" },
  tss: { min: null, max: 400, unit: "mg/L", label: "TSS" },
  temperature: { min: null, max: 43, unit: "°C", label: "Temp" },
  toxicity: { min: null, max: 0.5, unit: "", label: "Toxicity" },
};

/* ───────────────────────────────────────────────
   FALLBACK SIMULATOR (runs when backend is offline)
   ─────────────────────────────────────────────── */
const BASELINES = {
  ph: { mean: 7.8, std: 0.4, min: 2, max: 14 },
  cod: { mean: 320, std: 80, min: 50, max: 800 },
  bod: { mean: 180, std: 60, min: 20, max: 600 },
  tss: { mean: 250, std: 70, min: 30, max: 700 },
  temperature: { mean: 20, std: 3, min: 8, max: 50 },
  toxicity: { mean: 0.15, std: 0.08, min: 0, max: 1.0 },
};

function gaussianRandom() {
  // Box-Muller transform: converts two uniform random values into a standard normal sample.
  let u = 0, v = 0;
  while (u === 0) u = Math.random();
  while (v === 0) v = Math.random();
  return Math.sqrt(-2.0 * Math.log(u)) * Math.cos(2.0 * Math.PI * v);
}

/*
 * Mirrors the backend simulator so the dashboard works offline. Maintains running
 * sensor state between ticks and fires random anomaly events to keep demos realistic.
 */
class FallbackSimulator {
  constructor() {
    // Seed each sensor near its baseline mean so the first tick produces a plausible reading.
    this.state = {};
    this.t = 0;
    this.anomalyCountdown = 0;
    this.anomalyType = null;
    Object.entries(BASELINES).forEach(([k, v]) => {
      this.state[k] = v.mean + gaussianRandom() * v.std * 0.2;
    });
  }
  generate() {
    /*
     * Advances the simulation by one tick and returns an enriched payload shaped to
     * match the backend response format. Applies a diurnal scaling factor to
     * load-sensitive parameters (COD, BOD, TSS) and randomly triggers an anomaly
     * event with ~1.5% probability per tick. The payload mirrors the backend schema
     * so the UI handles live and simulated data through the same code path.
     */
    const hour = new Date().getHours();
    const diurnal = 1.0 + 0.3 * Math.sin(Math.PI * (hour - 6) / 12);
    const reading = {};
    if (this.anomalyCountdown <= 0 && Math.random() < 0.015) {
      this.anomalyType = ["gradual_leak", "sudden_dump", "sensor_drift"][Math.floor(Math.random() * 3)];
      this.anomalyCountdown = this.anomalyType === "sudden_dump" ? 3 : 15;
    }
    Object.entries(BASELINES).forEach(([p, cfg]) => {
      let noise = gaussianRandom() * cfg.std * 0.08;
      let value = ["cod", "bod", "tss"].includes(p) ? this.state[p] * diurnal + noise : this.state[p] + noise;
      this.state[p] += gaussianRandom() * cfg.std * 0.015;
      // Mean-reversion: gently pulls state back toward baseline each tick to prevent long-term drift.
      this.state[p] += (cfg.mean - this.state[p]) * 0.04;
      if (this.anomalyCountdown > 0) {
        if (this.anomalyType === "sudden_dump") {
          if (p === "cod") value *= 1.8;
          if (p === "bod") value *= 1.5;
          if (p === "ph") value -= 1.2;
          if (p === "tss") value *= 1.4;
        } else if (this.anomalyType === "gradual_leak") {
          if (p === "cod") value += this.anomalyCountdown * 8;
          if (p === "bod") value += this.anomalyCountdown * 5;
          if (p === "ph") value -= this.anomalyCountdown * 0.06;
        } else if (this.anomalyType === "sensor_drift") {
          if (p === "tss") value += this.anomalyCountdown * 6;
          if (p === "temperature") value += this.anomalyCountdown * 0.3;
        }
      }
      reading[p] = Math.max(cfg.min, Math.min(cfg.max, parseFloat(value.toFixed(2))));
    });
    if (this.anomalyCountdown > 0) this.anomalyCountdown--;
    else this.anomalyType = null;
    this.t++;

    // Build enriched payload matching backend format
    const compliance = localComplianceCheck(reading);
    return {
      timestamp: new Date().toISOString(),
      facility_id: "FACILITY_001",
      readings: reading,
      compliance: compliance,
      anomaly: { score: 0, is_anomaly: false },
      predictions: [],
      risk_score: localRiskScore(reading),
      scenario_status: { is_active: false, type: null },
    };
  }
}

function localComplianceCheck(r) {
  /*
   * Checks all sensor readings against CONSENT_LIMITS at two thresholds: exceeding
   * 100% of the limit triggers a VIOLATION; exceeding 85% triggers a WARNING. Returns
   * the strictest status across all parameters plus the lists of what failed.
   */
  const violations = [], warnings = [];
  Object.entries(CONSENT_LIMITS).forEach(([p, lim]) => {
    const v = r[p]; if (v == null) return;
    if (lim.max && v > lim.max) violations.push({ parameter: p, value: v, limit: lim.max });
    else if (lim.max && v > lim.max * 0.85) warnings.push({ parameter: p, value: v, threshold: lim.max * 0.85 });
    if (lim.min != null && v < lim.min) violations.push({ parameter: p, value: v, limit: lim.min });
    else if (lim.min != null && v < lim.min * 1.15) warnings.push({ parameter: p, value: v, threshold: lim.min * 1.15 });
  });
  return { status: violations.length ? "VIOLATION" : warnings.length ? "WARNING" : "COMPLIANT", violations, warnings };
}

function localRiskScore(r) {
  // Normalises each reading as a fraction of its consent limit and returns the mean as a 0–100 integer.
  let scores = [];
  Object.entries(CONSENT_LIMITS).forEach(([p, lim]) => {
    if (lim.max) scores.push(Math.min(1, r[p] / lim.max));
    if (lim.min != null) scores.push(Math.min(1, lim.min / Math.max(r[p], 0.01)));
  });
  return scores.length ? Math.round(scores.reduce((a, b) => a + b, 0) / scores.length * 100) : 0;
}

function predictBreach(history, param) {
  /*
   * Fits a linear regression over the last 20 readings for `param` and extrapolates
   * 20 steps ahead. Returns a breach prediction object if the slope exceeds 0.05 and
   * the projection crosses a consent limit; otherwise returns null. Requires at least
   * 8 readings to avoid spurious predictions at session start.
   */
  if (history.length < 8) return null;
  const recent = history.slice(-20);
  const n = recent.length;
  const ys = recent.map((r) => r.readings[param]);
  const xMean = (n - 1) / 2;
  const yMean = ys.reduce((a, b) => a + b, 0) / n;
  let num = 0, den = 0;
  for (let i = 0; i < n; i++) { num += (i - xMean) * (ys[i] - yMean); den += (i - xMean) ** 2; }
  if (den === 0) return null;
  const slope = num / den;
  const intercept = yMean - slope * xMean;
  const predicted = slope * (n + 20) + intercept;
  const lim = CONSENT_LIMITS[param];
  // 0.05 slope threshold filters noise; only fire on sustained upward or downward trends.
  if (lim.max && slope > 0.05 && predicted > lim.max) {
    const stepsTo = (lim.max - (slope * (n - 1) + intercept)) / slope;
    return { parameter: param, predicted: +predicted.toFixed(2), limit: lim.max, minutesUntil: Math.max(1, Math.round(stepsTo * 3 / 60 * 60)), trend: "rising", slope };
  }
  if (lim.min != null && slope < -0.05 && predicted < lim.min) {
    const stepsTo = (lim.min - (slope * (n - 1) + intercept)) / slope;
    return { parameter: param, predicted: +predicted.toFixed(2), limit: lim.min, minutesUntil: Math.max(1, Math.round(stepsTo * 3 / 60 * 60)), trend: "falling", slope };
  }
  return null;
}

const VALID_STATUSES = new Set(["COMPLIANT", "WARNING", "VIOLATION"]);

function validateReadings(rawReadings, prevReadings) {
  /*
   * Filters one raw readings object against the CONSENT_LIMITS keys. Numeric finite
   * values pass through; anything else (missing, null, NaN, string) is substituted
   * with the previous tick's value and the field name is recorded in `stale` so the
   * UI can flag it. Ensures one bad field never discards a whole payload.
   */
  const stale = [];
  const clean = {};
  for (const key of Object.keys(CONSENT_LIMITS)) {
    const v = rawReadings?.[key];
    if (typeof v === "number" && Number.isFinite(v)) {
      clean[key] = v;
    } else {
      stale.push(key);
      clean[key] = prevReadings?.[key];
    }
  }
  return { clean, stale };
}

/* ───────────────────────────────────────────────
   DESIGN TOKENS
   ─────────────────────────────────────────────── */
const C = {
  bg: "#06090F", surface: "#0D1321", surfaceHover: "#141D2F",
  border: "#1B2840", borderLight: "#243352",
  text: "#E8ECF2", textMuted: "#6B7A94", textDim: "#3E5068",
  cyan: "#00D4FF", cyanGlow: "rgba(0,212,255,0.12)", cyanDim: "rgba(0,212,255,0.06)",
  green: "#00E68A", greenGlow: "rgba(0,230,138,0.12)",
  amber: "#FFB020", amberGlow: "rgba(255,176,32,0.12)",
  red: "#FF4057", redGlow: "rgba(255,64,87,0.12)",
  purple: "#A78BFA",
};

const statusColor = { COMPLIANT: C.green, WARNING: C.amber, VIOLATION: C.red };
const statusBg = { COMPLIANT: C.greenGlow, WARNING: C.amberGlow, VIOLATION: C.redGlow };
const statusIcon = { COMPLIANT: "✓", WARNING: "⚠", VIOLATION: "✕" };

/* ───────────────────────────────────────────────
   COMPONENTS
   ─────────────────────────────────────────────── */
function StatusCard({ icon, label, value, sub, color }) {
  // Summary tile with a coloured accent bar, icon, label, large metric value, and optional sub-label.
  return (
    <div style={{ background: C.surface, borderRadius: 14, padding: "18px 22px", border: `1px solid ${C.border}`, flex: "1 1 0", minWidth: 150, position: "relative", overflow: "hidden" }}>
      <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 2, background: color || C.cyan, opacity: 0.6 }} />
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 12 }}>
        <span style={{ fontSize: 16 }}>{icon}</span>
        <span style={{ fontSize: 11, color: C.textMuted, textTransform: "uppercase", letterSpacing: "0.08em", fontWeight: 600 }}>{label}</span>
      </div>
      <div style={{ fontSize: 30, fontWeight: 700, color: color || C.text, lineHeight: 1, fontFamily: "'JetBrains Mono', 'SF Mono', monospace", fontVariantNumeric: "tabular-nums" }}>{value}</div>
      {sub && <div style={{ fontSize: 11, color: C.textDim, marginTop: 8 }}>{sub}</div>}
    </div>
  );
}

function SensorChart({ data, param, prediction }) {
  /*
   * Renders a time-series chart for a single sensor parameter. When a breach
   * prediction is active, appends a dashed forecast line using the regression slope.
   * Y-axis bounds are widened to always include the consent limit reference line
   * even when current readings are well within range.
   */
  const info = CONSENT_LIMITS[param];
  const chartData = data.map((r, i) => ({ i, value: r.readings[param], time: r._localTime }));
  if (prediction && prediction.slope) {
    const last = chartData[chartData.length - 1];
    if (last) for (let j = 1; j <= 8; j++) chartData.push({ i: last.i + j, predicted: +(last.value + prediction.slope * j).toFixed(2) });
  }
  const values = chartData.map((d) => d.value || d.predicted).filter(Boolean);
  let yMin = Math.floor(Math.min(...values) * 0.92);
  let yMax = Math.ceil(Math.max(...values) * 1.08);
  if (info.max) yMax = Math.max(yMax, Math.ceil(info.max * 1.12));
  if (info.min != null) yMin = Math.min(yMin, Math.floor(info.min * 0.88));
  const current = data.length > 0 ? data[data.length - 1].readings[param] : 0;
  const staleFields = data[data.length - 1]?._staleFields || [];
  const isStale = staleFields.includes(param);
  const isViolation = !isStale && ((info.max && current > info.max) || (info.min != null && current < info.min));
  const hasPrediction = prediction && prediction.minutesUntil != null;
  const accent = isStale ? C.red : isViolation ? C.red : hasPrediction ? C.amber : C.cyan;

  return (
    <div style={{ background: C.surface, borderRadius: 14, border: `1px solid ${isViolation ? C.red : hasPrediction ? C.amber : C.border}`, padding: "16px 18px", position: "relative", overflow: "hidden", transition: "border-color 0.3s" }}>
      <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 2, background: accent, opacity: 0.5 }} />
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
        <div style={{ display: "flex", alignItems: "baseline", gap: 8 }}>
          <span style={{ fontSize: 15, fontWeight: 700, color: C.text, fontFamily: "'JetBrains Mono', monospace" }}>{info.label}</span>
          {info.unit && <span style={{ fontSize: 10, color: C.textDim }}>{info.unit}</span>}
        </div>
        <span style={{ fontSize: 24, fontWeight: 800, color: accent, fontFamily: "'JetBrains Mono', monospace", fontVariantNumeric: "tabular-nums" }}>
          {isStale ? "ERR" : typeof current === "number" ? current.toFixed(param === "toxicity" ? 3 : 1) : "—"}
        </span>
      </div>
      {hasPrediction && (
        <div style={{ fontSize: 11, color: C.amber, background: C.amberGlow, borderRadius: 6, padding: "4px 10px", marginBottom: 8, display: "inline-flex", alignItems: "center", gap: 4, fontWeight: 600, fontFamily: "'JetBrains Mono', monospace" }}>
          <span>⚡</span> Breach in ~{prediction.minutesUntil}min
        </div>
      )}
      <ResponsiveContainer width="100%" height={110}>
        <LineChart data={chartData} margin={{ top: 4, right: 4, bottom: 0, left: -24 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={C.border} vertical={false} />
          <YAxis domain={[yMin, yMax]} tick={{ fontSize: 9, fill: C.textDim, fontFamily: "'JetBrains Mono', monospace" }} tickLine={false} axisLine={false} />
          <XAxis dataKey="i" hide />
          {info.max && <ReferenceLine y={info.max} stroke={C.red} strokeDasharray="6 3" strokeWidth={1.5} />}
          {info.min != null && <ReferenceLine y={info.min} stroke={C.red} strokeDasharray="6 3" strokeWidth={1.5} />}
          {info.max && <ReferenceLine y={info.max * 0.85} stroke={C.amber} strokeDasharray="3 3" strokeWidth={1} strokeOpacity={0.5} />}
          <Line type="monotone" dataKey="value" stroke={C.cyan} strokeWidth={2} dot={false} isAnimationActive={false} />
          <Line type="monotone" dataKey="predicted" stroke={C.amber} strokeWidth={2} strokeDasharray="5 3" dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

function AlertItem({ alert }) {
  // Single alert row, colour-coded by severity: red ✕ for violations, amber ⚠ for warnings, amber ⚡ for predictions, green ✓ for informational/recovery.
  const isV = alert.type === "VIOLATION";
  const isW = alert.type === "WARNING";
  const isP = alert.type === "PREDICTION";
  const color = isV ? C.red : (isW || isP) ? C.amber : C.green;
  const icon = isV ? "✕" : isW ? "⚠" : isP ? "⚡" : "✓";
  return (
    <div style={{ display: "flex", gap: 12, padding: "12px 14px", borderBottom: `1px solid ${C.border}`, alignItems: "flex-start", transition: "background 0.2s" }}>
      <div style={{ width: 24, height: 24, borderRadius: 6, background: isV ? C.redGlow : (isW || isP) ? C.amberGlow : C.greenGlow, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 12, color, fontWeight: 700, flexShrink: 0 }}>{icon}</div>
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ fontSize: 13, color: C.text, lineHeight: 1.5, fontFamily: "'JetBrains Mono', monospace" }}>{alert.message}</div>
        <div style={{ fontSize: 10, color: C.textDim, marginTop: 3, fontFamily: "'JetBrains Mono', monospace" }}>{alert.time}</div>
      </div>
    </div>
  );
}

function ComplianceBanner({ status, violations, predictions }) {
  /*
   * Renders a prominent banner when the facility is in VIOLATION or a predictive alert
   * is active. Returns null when fully compliant with no breach predictions so it
   * takes no space during normal operation.
   */
  if (status === "COMPLIANT" && predictions.length === 0) return null;
  const isV = status === "VIOLATION";
  const bg = isV ? C.redGlow : C.amberGlow;
  const color = isV ? C.red : C.amber;
  let msg = "";
  if (isV && violations.length > 0) msg = `ACTIVE VIOLATION — ${violations.map((v) => `${CONSENT_LIMITS[v.parameter]?.label || v.parameter}: ${v.value}`).join(", ")}`;
  else if (predictions.length > 0) { const p = predictions[0]; msg = `PREDICTIVE ALERT — ${CONSENT_LIMITS[p.parameter]?.label || p.parameter} ${p.trend === "rising" ? "trending ↑" : "trending ↓"} — breach in ~${p.minutesUntil}min`; }
  return (
    <div style={{ background: bg, border: `1px solid ${color}33`, borderRadius: 12, padding: "12px 18px", marginBottom: 18, display: "flex", alignItems: "center", gap: 12 }}>
      <div style={{ width: 32, height: 32, borderRadius: 8, background: `${color}22`, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 16, fontWeight: 700, color }}>{isV ? "✕" : "⚡"}</div>
      <span style={{ fontSize: 13, color, fontWeight: 700, flex: 1, fontFamily: "'JetBrains Mono', monospace" }}>{msg}</span>
    </div>
  );
}

const CONNECTION_BADGE = {
  connecting:   { color: C.amber, label: "Connecting" },
  live:         { color: C.green, label: "Live" },
  reconnecting: { color: C.amber, label: "Reconnecting" },
  disconnected: { color: C.red,   label: "Disconnected" },
  degraded:     { color: C.amber, label: "Degraded" },
};

function ConnectionBadge({ mode }) {
  // Pulsing dot and label reflecting the websocket lifecycle state. Falls back to the "connecting" style for unknown modes.
  const cfg = CONNECTION_BADGE[mode] || CONNECTION_BADGE.connecting;
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 5 }}>
        <div style={{ width: 7, height: 7, borderRadius: "50%", background: cfg.color, boxShadow: `0 0 8px ${cfg.color}`, animation: "pulse 2s infinite" }} />
        <span style={{ fontSize: 11, color: cfg.color, fontWeight: 600, fontFamily: "'JetBrains Mono', monospace", textTransform: "uppercase", letterSpacing: "0.05em" }}>
          {cfg.label}
        </span>
      </div>
      <span style={{ fontSize: 11, color: C.textDim, fontFamily: "'JetBrains Mono', monospace", fontVariantNumeric: "tabular-nums" }}>{new Date().toLocaleTimeString("en-GB")}</span>
    </div>
  );
}

/* ───────────────────────────────────────────────
   MAIN DASHBOARD
   ─────────────────────────────────────────────── */
export default function AquaSenseDashboard() {
  /*
   * Root dashboard component. Holds all live state — reading history, alerts,
   * compliance status, breach predictions, risk score, and anomaly score. Opens a
   * persistent websocket to the backend and reconnects with exponential backoff on
   * loss; the local simulator is no longer wired into the live data path and remains
   * only as dead code for future reimplementation. Scenario triggers always POST to
   * the backend and surface failures in the alert feed.
   */
  const [history, setHistory] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [latestCompliance, setLatestCompliance] = useState({ status: "COMPLIANT", violations: [], warnings: [] });
  const [predictions, setPredictions] = useState({});
  const [riskScore, setRiskScore] = useState(0);
  const [anomalyScore, setAnomalyScore] = useState(0);
  const [totalReadings, setTotalReadings] = useState(0);
  const [connectionMode, setConnectionMode] = useState("connecting");
  const [scenarioStatus, setScenarioStatus] = useState({ is_active: false });
  const [activePage, setActivePage] = useState("dashboard");
  const [reportState, setReportState] = useState({ status: "idle", id: null, error: null });
  const reportPollRef = useRef(null);

  const simulatorRef = useRef(null);
  const wsRef = useRef(null);
  const reconnectAttemptsRef = useRef(0);
  const reconnectTimerRef = useRef(null);
  const lastModeRef = useRef("connecting");
  const lastReadingsRef = useRef(null);
  const lastAnomalyScoreRef = useRef(0);

  const WS_URL = "ws://localhost:8000/ws/readings";
  const API_URL = "http://localhost:8000";

  const MAX_VISIBLE_ATTEMPTS = 5;
  const MAX_RECONNECT_DELAY = 30000;

  const addAlert = useCallback((type, message) => {
    // Prepends a timestamped alert to the feed and caps the list at 50 entries.
    const time = new Date().toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    setAlerts((prev) => [{ type, message, time, id: Date.now() + Math.random() }, ...prev].slice(0, 50));
  }, []);

  const processReading = useCallback((payload) => {
    /*
     * Validates one backend payload, appends it to the rolling 150-reading history, and
     * refreshes derived state. Per-field validation substitutes the previous tick's
     * value for any malformed reading and tags the payload with `_staleFields` so the
     * UI can flag affected charts as ERR. Trusts backend-computed compliance, risk,
     * anomaly, and predictions when their shapes look sound; otherwise falls back to
     * local computation defensively. Drives the live ↔ degraded lifecycle transition
     * from per-payload field health.
     */
    payload._localTime = new Date().toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit" });

    const { clean, stale } = validateReadings(payload.readings, lastReadingsRef.current);
    payload.readings = clean;
    payload._staleFields = stale;
    lastReadingsRef.current = clean;

    setHistory((prev) => {
      const next = [...prev, payload].slice(-150);

      // Only trust backend compliance if the status string is one of the three known values.
      const backendCompliance = payload.compliance;
      const compliance = (backendCompliance && VALID_STATUSES.has(backendCompliance.status))
        ? backendCompliance
        : localComplianceCheck(clean);
      setLatestCompliance(compliance);

      // Trust backend predictions when present and well-formed; otherwise extrapolate locally.
      let preds = {};
      if (Array.isArray(payload.predictions) && payload.predictions.length > 0) {
        payload.predictions.forEach((p) => { if (p?.parameter) preds[p.parameter] = p; });
      } else {
        Object.keys(CONSENT_LIMITS).forEach((param) => {
          const pred = predictBreach(next, param);
          if (pred) preds[param] = pred;
        });
      }
      setPredictions(preds);

      // Only trust finite numeric scores. Anomaly falls back to last known good rather than zero so a single bad payload doesn't blank the tile.
      setRiskScore(Number.isFinite(payload.risk_score) ? Math.round(payload.risk_score) : localRiskScore(clean));
      const rawAnomaly = payload.anomaly?.score;
      const anomaly = Number.isFinite(rawAnomaly) ? Math.round(rawAnomaly) : lastAnomalyScoreRef.current;
      lastAnomalyScoreRef.current = anomaly;
      setAnomalyScore(anomaly);
      if (payload.scenario_status) setScenarioStatus(payload.scenario_status);

      setTotalReadings((t) => t + 1);

      if (compliance.violations?.length > 0) {
        compliance.violations.forEach((v) => {
          addAlert("VIOLATION", `${CONSENT_LIMITS[v.parameter]?.label || v.parameter} breached: ${typeof v.value === "number" ? v.value.toFixed(2) : v.value} (limit: ${v.limit})`);
        });
      }
      if (compliance.warnings?.length > 0 && Math.random() < 0.3) {
        compliance.warnings.forEach((w) => {
          addAlert("WARNING", `${CONSENT_LIMITS[w.parameter]?.label || w.parameter} approaching threshold: ${typeof w.value === "number" ? w.value.toFixed(2) : w.value}`);
        });
      }
      Object.values(preds).forEach((p) => {
        if (Math.random() < 0.15) {
          addAlert("PREDICTION", `${CONSENT_LIMITS[p.parameter]?.label || p.parameter} predicted breach in ~${p.minutesUntil}min`);
        }
      });

      if (stale.length > 0) {
        const labels = stale.map((k) => CONSENT_LIMITS[k]?.label || k).join(", ");
        addAlert("VIOLATION", `Malformed reading: ${labels} — showing last known values`);
      }

      return next;
    });

    // live ↔ degraded transitions are driven purely by per-payload field health.
    if (lastModeRef.current === "live" || lastModeRef.current === "degraded") {
      const nextMode = stale.length > 0 ? "degraded" : "live";
      if (lastModeRef.current !== nextMode) {
        lastModeRef.current = nextMode;
        setConnectionMode(nextMode);
      }
    }
  }, [addAlert]);

  // ── WebSocket connection with exponential-backoff reconnect ──
  useEffect(() => {
    /*
     * Maintains one websocket to the backend. Any close or error schedules a reconnect
     * with exponential backoff capped at 30s; we never spin up the local simulator
     * automatically, so disconnects are surfaced honestly. After MAX_VISIBLE_ATTEMPTS
     * consecutive failures the badge flips to "disconnected" but the loop keeps
     * retrying so recovery is automatic once the backend returns.
     */
    let cancelled = false;

    function setMode(next) {
      if (lastModeRef.current === next) return false;
      lastModeRef.current = next;
      setConnectionMode(next);
      return true;
    }

    function connect() {
      if (cancelled) return;
      let ws;
      try {
        ws = new WebSocket(WS_URL);
      } catch (e) {
        console.error("Websocket constructor failed:", e);
        scheduleReconnect();
        return;
      }
      wsRef.current = ws;

      ws.onopen = () => {
        if (cancelled) return;
        const wasAway = reconnectAttemptsRef.current > 0;
        reconnectAttemptsRef.current = 0;
        if (reconnectTimerRef.current) {
          clearTimeout(reconnectTimerRef.current);
          reconnectTimerRef.current = null;
        }
        const transitioned = setMode("live");
        if (wasAway && transitioned) addAlert("INFO", "Websocket reconnected — live data resumed");
      };

      ws.onmessage = (event) => {
        let data;
        try {
          data = JSON.parse(event.data);
        } catch (e) {
          console.error("Parse error:", e);
          addAlert("VIOLATION", "Malformed JSON payload received");
          // Briefly mark the stream as degraded; the next clean payload will restore live.
          if (lastModeRef.current === "live") setMode("degraded");
          return;
        }
        processReading(data);
      };

      // onerror fires before onclose for socket-level failures; onclose handles the reconnect.
      ws.onerror = () => { /* handled via onclose */ };

      ws.onclose = () => {
        if (cancelled) return;
        scheduleReconnect();
      };
    }

    function scheduleReconnect() {
      if (cancelled || reconnectTimerRef.current) return;
      const attempts = reconnectAttemptsRef.current;
      // Jitter ±150ms to avoid synchronised reconnects across multiple tabs.
      const delay = Math.min(MAX_RECONNECT_DELAY, 1000 * 2 ** attempts) + (Math.random() - 0.5) * 300;
      reconnectAttemptsRef.current = attempts + 1;

      const nextMode = reconnectAttemptsRef.current > MAX_VISIBLE_ATTEMPTS ? "disconnected" : "reconnecting";
      const transitioned = setMode(nextMode);
      if (transitioned) {
        if (nextMode === "reconnecting") addAlert("WARNING", "Websocket disconnected — reconnecting");
        else if (nextMode === "disconnected") addAlert("VIOLATION", "Websocket disconnected — backend unreachable");
      }

      reconnectTimerRef.current = setTimeout(() => {
        reconnectTimerRef.current = null;
        connect();
      }, Math.max(0, delay));
    }

    connect();

    return () => {
      cancelled = true;
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
        reconnectTimerRef.current = null;
      }
      if (wsRef.current) {
        wsRef.current.onopen = null;
        wsRef.current.onmessage = null;
        wsRef.current.onerror = null;
        wsRef.current.onclose = null;
        try { wsRef.current.close(); } catch (e) { /* ignore */ }
        wsRef.current = null;
      }
    };
  }, [processReading, addAlert]);

  // ── Trigger scenario via REST ──
  const triggerScenario = async (type) => {
    /*
     * POSTs a scenario trigger to the backend. On network failure or a non-2xx response
     * logs the failure and surfaces it in the alert feed. The local simulator path is
     * no longer wired into the live stream, so injecting into it would have no visible
     * effect — kept as dead code for future reimplementation.
     */
    try {
      const res = await fetch(`${API_URL}/scenarios/trigger`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ scenario_type: type }),
      });
      if (!res.ok) addAlert("WARNING", `Scenario trigger failed: ${type} (HTTP ${res.status})`);
    } catch (e) {
      console.error("Scenario trigger failed:", e);
      addAlert("WARNING", "Scenario trigger failed: backend unreachable");
    }
  };

  // Polls the report status endpoint until the report leaves PENDING, then surfaces the result to the UI.
  const pollReport = useCallback((id) => {
    if (reportPollRef.current) clearInterval(reportPollRef.current);
    reportPollRef.current = setInterval(async () => {
      try {
        const res = await fetch(`${API_URL}/reports/${id}`);
        if (!res.ok) return;
        const data = await res.json();
        if (data.status === "COMPLETED") {
          clearInterval(reportPollRef.current);
          reportPollRef.current = null;
          setReportState({ status: "completed", id: data.id, error: null });
          addAlert("INFO", `Report #${data.id} ready for download.`);
        } else if (data.status === "FAILED") {
          clearInterval(reportPollRef.current);
          reportPollRef.current = null;
          setReportState({ status: "failed", id: data.id, error: data.error_message || "Unknown error" });
          addAlert("WARNING", `Report #${data.id} failed to generate.`);
        }
      } catch (e) {
        console.error("Report poll failed:", e);
      }
    }, 2000);
  }, [API_URL, addAlert]);

  const triggerReport = async () => {
    /* POST /reports/generate, then poll the status endpoint until COMPLETED or FAILED. */
    try {
      setReportState({ status: "generating", id: null, error: null });
      const res = await fetch(`${API_URL}/reports/generate`, { method: "POST" });
      if (!res.ok) {
        setReportState({ status: "failed", id: null, error: `HTTP ${res.status}` });
        addAlert("WARNING", `Report request failed (HTTP ${res.status}).`);
        return;
      }
      const data = await res.json();
      setReportState({ status: "generating", id: data.id, error: null });
      pollReport(data.id);
    } catch (e) {
      console.error("Report trigger failed:", e);
      setReportState({ status: "failed", id: null, error: "Backend unreachable" });
      addAlert("WARNING", "Report trigger failed: backend unreachable.");
    }
  };

  useEffect(() => () => { if (reportPollRef.current) clearInterval(reportPollRef.current); }, []);

  const activeAlerts = alerts.filter((a) => a.type === "VIOLATION" || a.type === "PREDICTION").length;
  const predictionsList = Object.values(predictions);

  return (
    <div style={{ fontFamily: "'JetBrains Mono', 'SF Mono', 'Fira Code', monospace", background: C.bg, color: C.text, minHeight: "100vh", display: "flex" }}>
      <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700;800&display=swap" rel="stylesheet" />

      {/* ── SIDEBAR ── */}
      <div style={{ width: 230, background: C.surface, borderRight: `1px solid ${C.border}`, display: "flex", flexDirection: "column", flexShrink: 0 }}>
        {/* Logo */}
        <div style={{ padding: "22px 20px 20px", borderBottom: `1px solid ${C.border}` }}>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <div style={{ width: 36, height: 36, borderRadius: 10, background: `linear-gradient(135deg, ${C.cyan}, #0891B2)`, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 18, fontWeight: 800, color: "#fff", boxShadow: `0 0 20px ${C.cyanGlow}` }}>A</div>
            <div>
              <div style={{ fontSize: 16, fontWeight: 800, color: C.text, letterSpacing: "-0.02em" }}>AquaSense</div>
              <div style={{ fontSize: 9, color: C.cyan, fontWeight: 700, letterSpacing: "0.12em", textTransform: "uppercase" }}>AI Platform</div>
            </div>
          </div>
        </div>

        {/* Nav */}
        <nav style={{ padding: "14px 10px", flex: 1 }}>
          {[
            { id: "dashboard", icon: "◉", label: "Live monitoring" },
            { id: "alerts", icon: "△", label: "Alerts", badge: activeAlerts },
            { id: "reports", icon: "◫", label: "Reports" },
            { id: "scenarios", icon: "⬡", label: "Scenarios" },
          ].map((item) => (
            <button key={item.id} onClick={() => setActivePage(item.id)} style={{
              display: "flex", alignItems: "center", gap: 10, width: "100%", padding: "10px 12px", borderRadius: 8, border: "none", cursor: "pointer", marginBottom: 3,
              background: activePage === item.id ? C.surfaceHover : "transparent",
              color: activePage === item.id ? C.text : C.textMuted,
              fontSize: 12, fontWeight: activePage === item.id ? 700 : 500, textAlign: "left", fontFamily: "inherit", transition: "all 0.15s",
            }}>
              <span style={{ fontSize: 14, opacity: activePage === item.id ? 1 : 0.5 }}>{item.icon}</span>
              <span style={{ flex: 1 }}>{item.label}</span>
              {item.badge > 0 && <span style={{ background: C.red, color: "#fff", fontSize: 9, fontWeight: 700, padding: "2px 6px", borderRadius: 8, minWidth: 16, textAlign: "center" }}>{item.badge}</span>}
            </button>
          ))}
        </nav>

        {/* Scenario Controls */}
        <div style={{ padding: "14px 14px 8px", borderTop: `1px solid ${C.border}` }}>
          <div style={{ fontSize: 10, color: C.textDim, textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: 10, fontWeight: 600 }}>Trigger Scenario</div>
          {[
            { type: "sudden_dump", label: "Sudden Dump", color: C.red },
            { type: "gradual_leak", label: "Gradual Leak", color: C.amber },
            { type: "sensor_drift", label: "Sensor Drift", color: C.purple },
          ].map((s) => (
            <button key={s.type} onClick={() => triggerScenario(s.type)} style={{
              width: "100%", padding: "7px 10px", marginBottom: 4, borderRadius: 6, border: `1px solid ${s.color}33`, background: `${s.color}11`, color: s.color,
              fontSize: 11, fontWeight: 600, cursor: "pointer", fontFamily: "inherit", textAlign: "left", transition: "all 0.15s",
            }}>
              ▸ {s.label}
            </button>
          ))}
          {scenarioStatus.is_active && (
            <div style={{ fontSize: 10, color: C.amber, marginTop: 6, padding: "4px 8px", background: C.amberGlow, borderRadius: 4 }}>
              Active: {scenarioStatus.type}
            </div>
          )}
        </div>

        {/* Facility Info */}
        <div style={{ padding: "14px 20px 18px", borderTop: `1px solid ${C.border}` }}>
          <div style={{ fontSize: 10, color: C.textDim, marginBottom: 5 }}>Facility</div>
          <div style={{ fontSize: 13, color: C.text, fontWeight: 700 }}>Meridian Industrial</div>
          <div style={{ fontSize: 10, color: C.textMuted }}>TWU/2024/0847</div>
        </div>
      </div>

      {/* ── MAIN CONTENT ── */}
      <div style={{ flex: 1, overflow: "auto", minWidth: 0 }}>
        {/* Topbar */}
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "16px 28px", borderBottom: `1px solid ${C.border}`, background: C.surface }}>
          <div>
            <h1 style={{ fontSize: 17, fontWeight: 800, margin: 0, color: C.text, letterSpacing: "-0.01em" }}>Live Monitoring</h1>
            <p style={{ fontSize: 11, color: C.textMuted, margin: 0, marginTop: 2 }}>Section 82 — Water Industry Act 1991</p>
          </div>
          <ConnectionBadge mode={connectionMode} />
        </div>

        <div style={{ padding: "22px 28px" }}>
          {/* Compliance Banner */}
          <ComplianceBanner status={latestCompliance.status} violations={latestCompliance.violations} predictions={predictionsList} />

          {/* Status Cards */}
          <div style={{ display: "flex", gap: 14, marginBottom: 22, flexWrap: "wrap" }}>
            <StatusCard icon={statusIcon[latestCompliance.status]} label="Compliance" value={latestCompliance.status} sub="Real-time status" color={statusColor[latestCompliance.status]} />
            <StatusCard icon="◈" label="Risk Score" value={`${riskScore}`} sub="Composite 0-100" color={riskScore > 75 ? C.red : riskScore > 55 ? C.amber : C.green} />
            <StatusCard icon="◎" label="Anomaly" value={`${anomalyScore}%`} sub="Isolation Forest" color={anomalyScore > 60 ? C.red : anomalyScore > 35 ? C.amber : C.cyan} />
            <StatusCard icon="△" label="Alerts" value={activeAlerts} sub={`${totalReadings} readings`} color={activeAlerts > 0 ? C.amber : C.green} />
          </div>

          {/* Sensor Charts */}
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: 14, marginBottom: 22 }}>
            {Object.keys(CONSENT_LIMITS).map((param) => (
              <SensorChart key={param} data={history} param={param} prediction={predictions[param] || null} />
            ))}
          </div>

          {/* Alert Feed */}
          <div style={{ background: C.surface, borderRadius: 14, border: `1px solid ${C.border}`, overflow: "hidden" }}>
            <div style={{ padding: "14px 18px", borderBottom: `1px solid ${C.border}`, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <span style={{ fontSize: 13, fontWeight: 700, color: C.text }}>Alert Feed</span>
              <span style={{ fontSize: 10, color: C.textDim }}>{alerts.length} events</span>
            </div>
            <div style={{ maxHeight: 280, overflowY: "auto" }}>
              {alerts.length === 0 ? (
                <div style={{ padding: 28, textAlign: "center", color: C.textDim, fontSize: 12 }}>Monitoring — no alerts yet</div>
              ) : (
                alerts.slice(0, 25).map((a) => <AlertItem key={a.id} alert={a} />)
              )}
            </div>
          </div>

          {/* Report CTA */}
          <div style={{ marginTop: 18, background: C.surface, borderRadius: 14, border: `1px solid ${C.border}`, padding: "20px 24px", display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12 }}>
            <div>
              <div style={{ fontSize: 14, fontWeight: 700, color: C.text, marginBottom: 4 }}>Compliance Report</div>
              <div style={{ fontSize: 11, color: C.textMuted }}>Generate Section 82 discharge compliance report</div>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
              {reportState.status === "generating" && (
                <span style={{ fontSize: 11, fontWeight: 700, color: C.amber, padding: "6px 10px", borderRadius: 6, background: "rgba(245,158,11,0.12)", border: `1px solid ${C.amber}` }}>
                  ◐ Generating…
                </span>
              )}
              {reportState.status === "completed" && reportState.id != null && (
                <a href={`${API_URL}/reports/download/${reportState.id}`} target="_blank" rel="noreferrer" style={{
                  fontSize: 11, fontWeight: 700, color: C.green, padding: "6px 10px", borderRadius: 6,
                  background: "rgba(16,185,129,0.12)", border: `1px solid ${C.green}`, textDecoration: "none",
                }}>
                  ✓ Download #{reportState.id}
                </a>
              )}
              {reportState.status === "failed" && (
                <span title={reportState.error || ""} style={{ fontSize: 11, fontWeight: 700, color: C.red, padding: "6px 10px", borderRadius: 6, background: "rgba(239,68,68,0.12)", border: `1px solid ${C.red}` }}>
                  ✕ Failed
                </span>
              )}
              <button
                onClick={triggerReport}
                disabled={reportState.status === "generating"}
                style={{
                  background: `linear-gradient(135deg, ${C.cyan}, #0891B2)`, color: "#fff", border: "none", borderRadius: 8, padding: "10px 22px",
                  fontSize: 12, fontWeight: 700,
                  cursor: reportState.status === "generating" ? "not-allowed" : "pointer",
                  opacity: reportState.status === "generating" ? 0.6 : 1,
                  fontFamily: "inherit", boxShadow: `0 0 20px ${C.cyanGlow}`,
                }}
              >
                ◫ Generate Report
              </button>
            </div>
          </div>
        </div>
      </div>

      <style>{`
        @keyframes pulse { 0%,100% { opacity:1 } 50% { opacity:0.3 } }
        * { box-sizing:border-box; margin:0 }
        ::-webkit-scrollbar { width:5px }
        ::-webkit-scrollbar-track { background:transparent }
        ::-webkit-scrollbar-thumb { background:${C.border}; border-radius:3px }
        ::-webkit-scrollbar-thumb:hover { background:${C.borderLight} }
      `}</style>
    </div>
  );
}
