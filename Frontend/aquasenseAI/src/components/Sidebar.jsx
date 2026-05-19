import { C, NAV_ITEMS } from "../lib/constants.js";
import { useAlertStore } from "../store/alertStore.js";

function countActiveAlerts(alerts) {
  /*
   * Active = VIOLATION, PREDICTION, or ANOMALY (the three categories an
   * operator should be currently watching). WARNING/INFO/local lifecycle
   * entries don't drive the badge.
   */
  let count = 0;
  for (const a of alerts) {
    if (a.type === "VIOLATION" || a.type === "PREDICTION" || a.type === "ANOMALY") count++;
  }
  return count;
}

export function Sidebar({ activePage, onSelectPage }) {
  /*
   * Primary navigation. Tabs are rendered as flat buttons (no router) so the
   * selected page is purely UI state. The Alerts entry carries a red badge
   * showing the count of currently active critical alerts, computed by
   * subscribing to the alert store directly so it stays accurate without
   * any prop wiring from the views.
   */
  const activeAlerts = useAlertStore((s) => countActiveAlerts(s.alerts));

  return (
    <div
      style={{
        width: 230,
        background: C.surface,
        borderRight: `1px solid ${C.border}`,
        display: "flex",
        flexDirection: "column",
        flexShrink: 0,
      }}
    >
      <div style={{ padding: "22px 20px 20px", borderBottom: `1px solid ${C.border}` }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <div
            style={{
              width: 36,
              height: 36,
              borderRadius: 10,
              background: `linear-gradient(135deg, ${C.cyan}, #0891B2)`,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontSize: 18,
              fontWeight: 800,
              color: "#fff",
              boxShadow: `0 0 20px ${C.cyanGlow}`,
            }}
          >
            A
          </div>
          <div>
            <div style={{ fontSize: 16, fontWeight: 800, color: C.text, letterSpacing: "-0.02em" }}>
              AquaSense
            </div>
            <div
              style={{
                fontSize: 9,
                color: C.cyan,
                fontWeight: 700,
                letterSpacing: "0.12em",
                textTransform: "uppercase",
              }}
            >
              AI Platform
            </div>
          </div>
        </div>
      </div>

      <nav style={{ padding: "14px 10px", flex: 1 }}>
        {NAV_ITEMS.map((item) => {
          const isActive = activePage === item.id;
          const badge = item.id === "alerts" ? activeAlerts : 0;
          return (
            <button
              key={item.id}
              onClick={() => onSelectPage(item.id)}
              style={{
                display: "flex",
                alignItems: "center",
                gap: 10,
                width: "100%",
                padding: "10px 12px",
                borderRadius: 8,
                border: "none",
                cursor: "pointer",
                marginBottom: 3,
                background: isActive ? C.surfaceHover : "transparent",
                color: isActive ? C.text : C.textMuted,
                fontSize: 12,
                fontWeight: isActive ? 700 : 500,
                textAlign: "left",
                fontFamily: "inherit",
                transition: "all 0.15s",
              }}
            >
              <span style={{ fontSize: 14, opacity: isActive ? 1 : 0.5 }}>{item.icon}</span>
              <span style={{ flex: 1 }}>{item.label}</span>
              {badge > 0 && (
                <span
                  style={{
                    background: C.red,
                    color: "#fff",
                    fontSize: 9,
                    fontWeight: 700,
                    padding: "2px 6px",
                    borderRadius: 8,
                    minWidth: 16,
                    textAlign: "center",
                  }}
                >
                  {badge}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      <div style={{ padding: "14px 20px 18px", borderTop: `1px solid ${C.border}` }}>
        <div style={{ fontSize: 10, color: C.textDim, marginBottom: 5 }}>Facility</div>
        <div style={{ fontSize: 13, color: C.text, fontWeight: 700 }}>Meridian Industrial</div>
        <div style={{ fontSize: 10, color: C.textMuted }}>TWU/2024/0847</div>
      </div>
    </div>
  );
}
