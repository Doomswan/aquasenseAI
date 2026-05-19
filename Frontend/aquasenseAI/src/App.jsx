import { useCallback, useState } from "react";

import { Sidebar } from "./components/Sidebar.jsx";
import { TopBar } from "./components/TopBar.jsx";
import { useAlertHistory } from "./hooks/useAlertHistory.js";
import { useLiveStream } from "./hooks/useLiveStream.js";
import { C } from "./lib/constants.js";
import { AlertsView } from "./views/Alerts.jsx";
import { LiveMonitoring } from "./views/LiveMonitoring.jsx";
import { ReportsView } from "./views/Reports.jsx";
import { ScenariosView } from "./views/Scenarios.jsx";

function ActiveView({ activePage, onSelectPage }) {
  switch (activePage) {
    case "alerts":
      return <AlertsView />;
    case "reports":
      return <ReportsView />;
    case "scenarios":
      return <ScenariosView />;
    case "dashboard":
    default:
      return <LiveMonitoring onJumpToAlerts={() => onSelectPage("alerts")} />;
  }
}

export default function App() {
  /*
   * Root application shell.
   *
   * Mounts the websocket stream and the REST-seed for alert history exactly
   * once. Tab switching is purely UI state; live data and alert history live
   * in module-level stores so views can mount and unmount freely without
   * losing the current operational picture.
   */
  const [activePage, setActivePage] = useState("dashboard");
  const selectPage = useCallback((next) => setActivePage(next), []);

  useLiveStream();
  useAlertHistory();

  return (
    <div
      style={{
        fontFamily: "'JetBrains Mono', 'SF Mono', 'Fira Code', monospace",
        background: C.bg,
        color: C.text,
        minHeight: "100vh",
        display: "flex",
      }}
    >
      <Sidebar activePage={activePage} onSelectPage={selectPage} />
      <div style={{ flex: 1, overflow: "auto", minWidth: 0, display: "flex", flexDirection: "column" }}>
        <TopBar activePage={activePage} />
        <ActiveView activePage={activePage} onSelectPage={selectPage} />
      </div>
    </div>
  );
}
