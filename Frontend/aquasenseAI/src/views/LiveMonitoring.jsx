import { C, CONSENT_LIMITS, TRANSIENT_FEED_LIMIT } from "../lib/constants.js";
import { AlertRow } from "../components/AlertRow.jsx";
import { ComplianceBanner } from "../components/ComplianceBanner.jsx";
import { SensorChart } from "../components/SensorChart.jsx";
import { StatusCards } from "../components/StatusCards.jsx";
import { useAlertStore } from "../store/alertStore.js";
import { useLive } from "../store/liveStore.js";

function countActiveAlerts(alerts) {
  let count = 0;
  for (const a of alerts) {
    if (a.type === "VIOLATION" || a.type === "PREDICTION" || a.type === "ANOMALY") count++;
  }
  return count;
}

export function LiveMonitoring({ onJumpToAlerts }) {
  /*
   * Real-time operational view: status summary row, 2×3 sensor chart grid,
   * compliance banner, and a short transient feed of the most recent alerts.
   * The full audit history lives on the Alerts tab — the transient feed is
   * sized to TRANSIENT_FEED_LIMIT so the page stays scannable without
   * scrolling away from the charts.
   */
  const history = useLive((s) => s.history);
  const compliance = useLive((s) => s.latestCompliance);
  const predictions = useLive((s) => s.predictions);
  const riskScore = useLive((s) => s.riskScore);
  const anomalyScore = useLive((s) => s.anomalyScore);
  const totalReadings = useLive((s) => s.totalReadings);
  const alerts = useAlertStore((s) => s.alerts);

  const predictionsList = Object.values(predictions || {});
  const activeAlerts = countActiveAlerts(alerts);
  const recentAlerts = alerts.slice(0, TRANSIENT_FEED_LIMIT);

  return (
    <div style={{ padding: "22px 28px" }}>
      <ComplianceBanner
        status={compliance.status}
        violations={compliance.violations}
        predictions={predictionsList}
      />

      <StatusCards
        complianceStatus={compliance.status}
        riskScore={riskScore}
        anomalyScore={anomalyScore}
        activeAlerts={activeAlerts}
        totalReadings={totalReadings}
      />

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))",
          gap: 14,
          marginBottom: 22,
        }}
      >
        {Object.keys(CONSENT_LIMITS).map((param) => (
          <SensorChart
            key={param}
            data={history}
            param={param}
            prediction={predictions[param] || null}
          />
        ))}
      </div>

      <div
        style={{
          background: C.surface,
          borderRadius: 14,
          border: `1px solid ${C.border}`,
          overflow: "hidden",
        }}
      >
        <div
          style={{
            padding: "14px 18px",
            borderBottom: `1px solid ${C.border}`,
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
          }}
        >
          <span style={{ fontSize: 13, fontWeight: 700, color: C.text }}>Recent Activity</span>
          <button
            type="button"
            onClick={() => onJumpToAlerts?.()}
            style={{
              fontSize: 10,
              color: C.cyan,
              background: "transparent",
              border: "none",
              cursor: "pointer",
              fontFamily: "inherit",
              fontWeight: 600,
              letterSpacing: "0.04em",
              textTransform: "uppercase",
            }}
          >
            Open full history →
          </button>
        </div>
        <div>
          {recentAlerts.length === 0 ? (
            <div style={{ padding: 28, textAlign: "center", color: C.textDim, fontSize: 12 }}>
              Monitoring — no alerts yet
            </div>
          ) : (
            recentAlerts.map((a) => <AlertRow key={a.id} alert={a} dense />)
          )}
        </div>
      </div>
    </div>
  );
}
