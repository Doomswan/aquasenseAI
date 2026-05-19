import { ALERT_VISUAL, C } from "../lib/constants.js";
import { formatTimestamp, parameterLabel } from "../lib/format.js";

export function AlertRow({ alert, dense = false }) {
  /*
   * Renders one alert in the feed. Severity drives both the icon and the
   * accent colour: red ✕ for VIOLATION and ANOMALY, amber ⚠ for WARNING and
   * ⚡ for PREDICTION, green ✓ for INFO. The footer line carries timestamp,
   * parameter label, and a "local" tag for client-side-only events so
   * operators can tell at a glance which rows came from the backend.
   */
  const visual = ALERT_VISUAL[alert.type] || ALERT_VISUAL.INFO;

  return (
    <div
      style={{
        display: "flex",
        gap: 12,
        padding: dense ? "10px 14px" : "12px 16px",
        borderBottom: `1px solid ${C.border}`,
        alignItems: "flex-start",
      }}
    >
      <div
        style={{
          width: 24,
          height: 24,
          borderRadius: 6,
          background: visual.glow,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontSize: 12,
          color: visual.color,
          fontWeight: 700,
          flexShrink: 0,
        }}
      >
        {visual.icon}
      </div>
      <div style={{ flex: 1, minWidth: 0 }}>
        <div
          style={{
            fontSize: 13,
            color: C.text,
            lineHeight: 1.5,
            fontFamily: "'JetBrains Mono', monospace",
            wordBreak: "break-word",
          }}
        >
          {alert.message}
        </div>
        <div
          style={{
            display: "flex",
            gap: 10,
            marginTop: 3,
            fontSize: 10,
            color: C.textDim,
            fontFamily: "'JetBrains Mono', monospace",
          }}
        >
          <span>{formatTimestamp(alert.timestamp)}</span>
          {alert.parameter && <span>{parameterLabel(alert.parameter)}</span>}
          {alert.local && <span style={{ color: C.textMuted }}>local</span>}
        </div>
      </div>
    </div>
  );
}
