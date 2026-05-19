import { useEffect, useState } from "react";

import { C, CONNECTION_BADGE } from "../lib/constants.js";
import { formatClockTime } from "../lib/format.js";

export function ConnectionBadge({ mode }) {
  /*
   * Pulsing-dot indicator showing the websocket lifecycle state alongside a
   * live clock. The clock ticks independently of the store so the operator
   * always sees a current time even during reconnect pauses.
   */
  const cfg = CONNECTION_BADGE[mode] || CONNECTION_BADGE.connecting;
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(id);
  }, []);

  return (
    <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
        <div
          style={{
            width: 7,
            height: 7,
            borderRadius: "50%",
            background: cfg.color,
            boxShadow: `0 0 8px ${cfg.color}`,
            animation: "pulse 2s infinite",
          }}
        />
        <span
          style={{
            fontSize: 11,
            color: cfg.color,
            fontWeight: 600,
            fontFamily: "'JetBrains Mono', monospace",
            textTransform: "uppercase",
            letterSpacing: "0.05em",
          }}
        >
          {cfg.label}
        </span>
      </div>
      <span
        style={{
          fontSize: 11,
          color: C.textDim,
          fontFamily: "'JetBrains Mono', monospace",
          fontVariantNumeric: "tabular-nums",
        }}
      >
        {formatClockTime(now)}
      </span>
    </div>
  );
}
