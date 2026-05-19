import { useMemo, useState } from "react";

import { ALERT_VISUAL, C } from "../lib/constants.js";
import { AlertRow } from "../components/AlertRow.jsx";
import { useAlertStore } from "../store/alertStore.js";

const FILTERS = [
  { id: "all", label: "All" },
  { id: "VIOLATION", label: "Violations" },
  { id: "WARNING", label: "Warnings" },
  { id: "PREDICTION", label: "Predictions" },
  { id: "ANOMALY", label: "Anomalies" },
];

function FilterChip({ active, color, onClick, children }) {
  return (
    <button
      type="button"
      onClick={onClick}
      style={{
        fontSize: 11,
        padding: "6px 12px",
        borderRadius: 999,
        border: `1px solid ${active ? color : C.border}`,
        background: active ? `${color}22` : "transparent",
        color: active ? color : C.textMuted,
        cursor: "pointer",
        fontFamily: "inherit",
        fontWeight: 600,
        letterSpacing: "0.04em",
        textTransform: "uppercase",
        transition: "all 0.15s",
      }}
    >
      {children}
    </button>
  );
}

export function AlertsView() {
  /*
   * Persistent incident audit feed.
   *
   * Renders every alert the store has — both backend-persisted records seeded
   * via REST and live deltas pushed over the websocket. Includes a coarse
   * type filter and the hydrate state so an operator can tell whether the
   * list reflects the server or just the current session.
   */
  const alerts = useAlertStore((s) => s.alerts);
  const hydrated = useAlertStore((s) => s.hydrated);
  const [filter, setFilter] = useState("all");

  const filtered = useMemo(() => {
    if (filter === "all") return alerts;
    return alerts.filter((a) => a.type === filter);
  }, [alerts, filter]);

  return (
    <div style={{ padding: "22px 28px" }}>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          marginBottom: 14,
          flexWrap: "wrap",
          gap: 10,
        }}
      >
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          {FILTERS.map((f) => (
            <FilterChip
              key={f.id}
              active={filter === f.id}
              color={f.id === "all" ? C.cyan : ALERT_VISUAL[f.id]?.color || C.cyan}
              onClick={() => setFilter(f.id)}
            >
              {f.label}
            </FilterChip>
          ))}
        </div>
        <div style={{ fontSize: 11, color: C.textDim, fontFamily: "'JetBrains Mono', monospace" }}>
          {hydrated ? `${alerts.length} events` : "Loading history…"}
        </div>
      </div>

      <div
        style={{
          background: C.surface,
          borderRadius: 14,
          border: `1px solid ${C.border}`,
          overflow: "hidden",
        }}
      >
        {filtered.length === 0 ? (
          <div style={{ padding: 36, textAlign: "center", color: C.textDim, fontSize: 12 }}>
            {hydrated
              ? "No alerts match this filter."
              : "Connecting to backend — alert history will appear shortly."}
          </div>
        ) : (
          filtered.map((a) => <AlertRow key={a.id} alert={a} />)
        )}
      </div>
    </div>
  );
}
