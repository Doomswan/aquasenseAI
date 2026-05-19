import { API_URL, C } from "../lib/constants.js";
import { useReportGeneration } from "../hooks/useReportGeneration.js";

export function ReportsView() {
  /*
   * Compliance report panel. The Generate button calls /reports/generate and
   * the hook polls /reports/{id} every 2s until the status flips. While a
   * report is generating the button is disabled; when complete a download
   * link replaces the status pill.
   */
  const { reportState, triggerReport } = useReportGeneration();
  const isGenerating = reportState.status === "generating";

  return (
    <div style={{ padding: "22px 28px" }}>
      <div
        style={{
          background: C.surface,
          borderRadius: 14,
          border: `1px solid ${C.border}`,
          padding: "24px 28px",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 14,
        }}
      >
        <div>
          <div style={{ fontSize: 15, fontWeight: 700, color: C.text, marginBottom: 6 }}>
            Compliance Report
          </div>
          <div style={{ fontSize: 12, color: C.textMuted, maxWidth: 460, lineHeight: 1.5 }}>
            Generate a Section 82 discharge compliance report covering the most
            recent 24 hours. The report includes risk-score timeline, embedded
            charts, predicted breach windows, and incident chronology.
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          {isGenerating && (
            <span
              style={{
                fontSize: 11,
                fontWeight: 700,
                color: C.amber,
                padding: "6px 10px",
                borderRadius: 6,
                background: C.amberGlow,
                border: `1px solid ${C.amber}`,
              }}
            >
              ◐ Generating…
            </span>
          )}
          {reportState.status === "completed" && reportState.id != null && (
            <a
              href={`${API_URL}/reports/download/${reportState.id}`}
              target="_blank"
              rel="noreferrer"
              style={{
                fontSize: 11,
                fontWeight: 700,
                color: C.green,
                padding: "6px 10px",
                borderRadius: 6,
                background: C.greenGlow,
                border: `1px solid ${C.green}`,
                textDecoration: "none",
              }}
            >
              ✓ Download #{reportState.id}
            </a>
          )}
          {reportState.status === "failed" && (
            <span
              title={reportState.error || ""}
              style={{
                fontSize: 11,
                fontWeight: 700,
                color: C.red,
                padding: "6px 10px",
                borderRadius: 6,
                background: C.redGlow,
                border: `1px solid ${C.red}`,
              }}
            >
              ✕ Failed
            </span>
          )}
          <button
            type="button"
            onClick={triggerReport}
            disabled={isGenerating}
            style={{
              background: `linear-gradient(135deg, ${C.cyan}, #0891B2)`,
              color: "#fff",
              border: "none",
              borderRadius: 8,
              padding: "10px 22px",
              fontSize: 12,
              fontWeight: 700,
              cursor: isGenerating ? "not-allowed" : "pointer",
              opacity: isGenerating ? 0.6 : 1,
              fontFamily: "inherit",
              boxShadow: `0 0 20px ${C.cyanGlow}`,
            }}
          >
            ◫ Generate Report
          </button>
        </div>
      </div>
    </div>
  );
}
