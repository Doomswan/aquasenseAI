import { C } from "../lib/constants.js";
import { useLive } from "../store/liveStore.js";
import { ConnectionBadge } from "./ConnectionBadge.jsx";

const TAB_HEADERS = {
  dashboard: { title: "Live Monitoring", sub: "Section 82 — Water Industry Act 1991" },
  alerts: { title: "Alerts", sub: "Persistent incident history" },
  reports: { title: "Reports", sub: "Compliance report generation" },
  scenarios: { title: "Scenarios", sub: "Inject controlled anomalies for testing" },
};

export function TopBar({ activePage }) {
  /*
   * Top strip showing the current view's title and the websocket health badge.
   * Mode is read directly from the live store so the badge updates without the
   * surrounding view having to re-render.
   */
  const mode = useLive((s) => s.connectionMode);
  const header = TAB_HEADERS[activePage] || TAB_HEADERS.dashboard;

  return (
    <div
      style={{
        display: "flex",
        justifyContent: "space-between",
        alignItems: "center",
        padding: "16px 28px",
        borderBottom: `1px solid ${C.border}`,
        background: C.surface,
      }}
    >
      <div>
        <h1
          style={{
            fontSize: 17,
            fontWeight: 800,
            margin: 0,
            color: C.text,
            letterSpacing: "-0.01em",
          }}
        >
          {header.title}
        </h1>
        <p style={{ fontSize: 11, color: C.textMuted, margin: 0, marginTop: 2 }}>{header.sub}</p>
      </div>
      <ConnectionBadge mode={mode} />
    </div>
  );
}
