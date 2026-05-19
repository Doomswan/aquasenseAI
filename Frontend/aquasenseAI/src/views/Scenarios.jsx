import { API_URL, C, SCENARIO_BUTTONS } from "../lib/constants.js";
import { addLocalAlert } from "../store/alertStore.js";
import { useLive } from "../store/liveStore.js";

async function triggerScenario(type) {
  /*
   * Fire-and-forget POST to the scenario trigger endpoint. Surface any HTTP
   * or network failure into the alert store so the operator can see what
   * happened without watching the console.
   */
  try {
    const res = await fetch(`${API_URL}/scenarios/trigger`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scenario_type: type }),
    });
    if (!res.ok) {
      addLocalAlert("WARNING", `Scenario trigger failed: ${type} (HTTP ${res.status})`);
    }
  } catch (e) {
    console.error("Scenario trigger failed:", e);
    addLocalAlert("WARNING", "Scenario trigger failed: backend unreachable");
  }
}

export function ScenariosView() {
  /*
   * Manual anomaly injection panel. Buttons POST a scenario type to the
   * backend simulator and the active scenario indicator reads the current
   * scenario state from the live store so the operator can confirm the
   * injection landed.
   */
  const scenarioStatus = useLive((s) => s.scenarioStatus);

  return (
    <div style={{ padding: "22px 28px" }}>
      <div
        style={{
          background: C.surface,
          borderRadius: 14,
          border: `1px solid ${C.border}`,
          padding: "22px 26px",
        }}
      >
        <div style={{ marginBottom: 18 }}>
          <div style={{ fontSize: 15, fontWeight: 700, color: C.text, marginBottom: 6 }}>
            Inject Anomaly Scenarios
          </div>
          <div style={{ fontSize: 12, color: C.textMuted, lineHeight: 1.5, maxWidth: 540 }}>
            Trigger a controlled anomaly in the simulator to verify alert flow,
            prediction response, and report behaviour. Scenarios run for a
            randomised duration before the simulator recovers automatically.
          </div>
        </div>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
            gap: 12,
            marginBottom: 18,
          }}
        >
          {SCENARIO_BUTTONS.map((s) => (
            <button
              key={s.type}
              type="button"
              onClick={() => triggerScenario(s.type)}
              style={{
                padding: "14px 16px",
                borderRadius: 10,
                border: `1px solid ${s.color}44`,
                background: `${s.color}11`,
                color: s.color,
                fontSize: 13,
                fontWeight: 700,
                cursor: "pointer",
                fontFamily: "inherit",
                textAlign: "left",
                transition: "all 0.15s",
              }}
            >
              ▸ {s.label}
            </button>
          ))}
        </div>

        {scenarioStatus?.is_active ? (
          <div
            style={{
              fontSize: 11,
              color: C.amber,
              padding: "8px 12px",
              background: C.amberGlow,
              border: `1px solid ${C.amber}44`,
              borderRadius: 6,
              fontWeight: 600,
              fontFamily: "'JetBrains Mono', monospace",
            }}
          >
            Active scenario: {scenarioStatus.type || "unknown"}
          </div>
        ) : (
          <div style={{ fontSize: 11, color: C.textDim, fontFamily: "'JetBrains Mono', monospace" }}>
            No scenario currently active.
          </div>
        )}
      </div>
    </div>
  );
}
