import { C } from "../lib/constants.js";
import { parameterLabel } from "../lib/format.js";

export function ComplianceBanner({ status, violations, predictions }) {
  /*
   * Persistent banner for active critical states.
   *
   * Surfaces an ACTIVE VIOLATION line when one or more parameters are out of
   * consent, or a PREDICTIVE ALERT line when a breach is forecast within the
   * predictor horizon. Returns null during compliant operation with no
   * pending predictions so it takes no vertical space.
   */
  const preds = predictions || [];
  if (status === "COMPLIANT" && preds.length === 0) return null;

  const isViolation = status === "VIOLATION";
  const color = isViolation ? C.red : C.amber;
  const glow = isViolation ? C.redGlow : C.amberGlow;
  const icon = isViolation ? "✕" : "⚡";

  let message = "";
  if (isViolation && violations?.length > 0) {
    message = `ACTIVE VIOLATION — ${violations
      .map((v) => `${parameterLabel(v.parameter)}: ${v.value}`)
      .join(", ")}`;
  } else if (preds.length > 0) {
    const p = preds[0];
    const minutes = p.minutes_until_breach ?? p.minutesUntil;
    const trendArrow = p.trend === "rising" ? "↑" : p.trend === "falling" ? "↓" : "";
    message = `PREDICTIVE ALERT — ${parameterLabel(p.parameter)} trending ${trendArrow} — breach in ~${Math.round(minutes ?? 0)}min`;
  }

  return (
    <div
      style={{
        background: glow,
        border: `1px solid ${color}33`,
        borderRadius: 12,
        padding: "12px 18px",
        marginBottom: 18,
        display: "flex",
        alignItems: "center",
        gap: 12,
      }}
    >
      <div
        style={{
          width: 32,
          height: 32,
          borderRadius: 8,
          background: `${color}22`,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontSize: 16,
          fontWeight: 700,
          color,
        }}
      >
        {icon}
      </div>
      <span
        style={{
          fontSize: 13,
          color,
          fontWeight: 700,
          flex: 1,
          fontFamily: "'JetBrains Mono', monospace",
        }}
      >
        {message}
      </span>
    </div>
  );
}
