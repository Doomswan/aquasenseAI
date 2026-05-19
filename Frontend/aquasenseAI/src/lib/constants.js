export const API_URL = "http://localhost:8000";
export const WS_URL = "ws://localhost:8000/ws/readings";

export const HISTORY_LIMIT = 150;
export const TRANSIENT_FEED_LIMIT = 10;
export const MAX_RECONNECT_DELAY_MS = 30000;
export const MAX_VISIBLE_RECONNECT_ATTEMPTS = 5;

export const CONSENT_LIMITS = {
  ph: { min: 6.0, max: 10.0, unit: "", label: "pH" },
  cod: { min: null, max: 500, unit: "mg/L", label: "COD" },
  bod: { min: null, max: 350, unit: "mg/L", label: "BOD" },
  tss: { min: null, max: 400, unit: "mg/L", label: "TSS" },
  temperature: { min: null, max: 43, unit: "°C", label: "Temp" },
  toxicity: { min: null, max: 0.5, unit: "", label: "Toxicity" },
};

export const C = {
  bg: "#06090F", surface: "#0D1321", surfaceHover: "#141D2F",
  border: "#1B2840", borderLight: "#243352",
  text: "#E8ECF2", textMuted: "#6B7A94", textDim: "#3E5068",
  cyan: "#00D4FF", cyanGlow: "rgba(0,212,255,0.12)", cyanDim: "rgba(0,212,255,0.06)",
  green: "#00E68A", greenGlow: "rgba(0,230,138,0.12)",
  amber: "#FFB020", amberGlow: "rgba(255,176,32,0.12)",
  red: "#FF4057", redGlow: "rgba(255,64,87,0.12)",
  purple: "#A78BFA",
};

export const STATUS_COLOR = { COMPLIANT: C.green, WARNING: C.amber, VIOLATION: C.red };
export const STATUS_BG = { COMPLIANT: C.greenGlow, WARNING: C.amberGlow, VIOLATION: C.redGlow };
export const STATUS_ICON = { COMPLIANT: "✓", WARNING: "⚠", VIOLATION: "✕" };

export const CONNECTION_BADGE = {
  connecting:   { color: C.amber, label: "Connecting" },
  live:         { color: C.green, label: "Live" },
  reconnecting: { color: C.amber, label: "Reconnecting" },
  disconnected: { color: C.red,   label: "Disconnected" },
  degraded:     { color: C.amber, label: "Degraded" },
};

export const ALERT_VISUAL = {
  VIOLATION: { color: C.red, glow: C.redGlow, icon: "✕" },
  WARNING:   { color: C.amber, glow: C.amberGlow, icon: "⚠" },
  PREDICTION:{ color: C.amber, glow: C.amberGlow, icon: "⚡" },
  ANOMALY:   { color: C.red, glow: C.redGlow, icon: "◎" },
  INFO:      { color: C.green, glow: C.greenGlow, icon: "✓" },
};

export const SCENARIO_BUTTONS = [
  { type: "sudden_dump", label: "Sudden Dump", color: C.red },
  { type: "gradual_leak", label: "Gradual Leak", color: C.amber },
  { type: "sensor_drift", label: "Sensor Drift", color: C.purple },
];

export const NAV_ITEMS = [
  { id: "dashboard", icon: "◉", label: "Live monitoring" },
  { id: "alerts", icon: "△", label: "Alerts" },
  { id: "reports", icon: "◫", label: "Reports" },
  { id: "scenarios", icon: "⬡", label: "Scenarios" },
];
