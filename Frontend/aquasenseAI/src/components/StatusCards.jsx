import { C, STATUS_COLOR, STATUS_ICON } from "../lib/constants.js";

function StatusCard({ icon, label, value, sub, color }) {
  /*
   * Summary tile with a coloured accent bar, icon, label, large metric value,
   * and an optional sub-label. Used in the Live Monitoring header row to give
   * an at-a-glance read of compliance, risk, anomaly, and active alert counts.
   */
  return (
    <div
      style={{
        background: C.surface,
        borderRadius: 14,
        padding: "18px 22px",
        border: `1px solid ${C.border}`,
        flex: "1 1 0",
        minWidth: 150,
        position: "relative",
        overflow: "hidden",
      }}
    >
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 2,
          background: color || C.cyan,
          opacity: 0.6,
        }}
      />
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 12 }}>
        <span style={{ fontSize: 16 }}>{icon}</span>
        <span
          style={{
            fontSize: 11,
            color: C.textMuted,
            textTransform: "uppercase",
            letterSpacing: "0.08em",
            fontWeight: 600,
          }}
        >
          {label}
        </span>
      </div>
      <div
        style={{
          fontSize: 30,
          fontWeight: 700,
          color: color || C.text,
          lineHeight: 1,
          fontFamily: "'JetBrains Mono', 'SF Mono', monospace",
          fontVariantNumeric: "tabular-nums",
        }}
      >
        {value}
      </div>
      {sub && <div style={{ fontSize: 11, color: C.textDim, marginTop: 8 }}>{sub}</div>}
    </div>
  );
}

export function StatusCards({
  complianceStatus,
  riskScore,
  anomalyScore,
  activeAlerts,
  totalReadings,
}) {
  /*
   * The four-tile summary row. Colour thresholds for risk and anomaly mirror
   * the operational severity bands used elsewhere in the dashboard so a glance
   * at the row matches the colour state of the charts below.
   */
  const riskColor = riskScore > 75 ? C.red : riskScore > 55 ? C.amber : C.green;
  const anomalyColor = anomalyScore > 60 ? C.red : anomalyScore > 35 ? C.amber : C.cyan;
  const alertColor = activeAlerts > 0 ? C.amber : C.green;

  return (
    <div style={{ display: "flex", gap: 14, marginBottom: 22, flexWrap: "wrap" }}>
      <StatusCard
        icon={STATUS_ICON[complianceStatus] || "?"}
        label="Compliance"
        value={complianceStatus}
        sub="Real-time status"
        color={STATUS_COLOR[complianceStatus] || C.textMuted}
      />
      <StatusCard
        icon="◈"
        label="Risk Score"
        value={`${riskScore}`}
        sub="Composite 0–100"
        color={riskColor}
      />
      <StatusCard
        icon="◎"
        label="Anomaly"
        value={`${anomalyScore}%`}
        sub="Isolation Forest"
        color={anomalyColor}
      />
      <StatusCard
        icon="△"
        label="Active Alerts"
        value={activeAlerts}
        sub={`${totalReadings} readings`}
        color={alertColor}
      />
    </div>
  );
}
