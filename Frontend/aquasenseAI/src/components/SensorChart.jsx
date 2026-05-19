import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  XAxis,
  YAxis,
} from "recharts";

import { C, CONSENT_LIMITS } from "../lib/constants.js";

export function SensorChart({ data, param, prediction }) {
  /*
   * Time-series chart for one sensor parameter with consent limits overlaid
   * as red dashed reference lines and the 85% warning threshold as a softer
   * amber line. When a breach prediction is active the regression slope is
   * extrapolated 8 ticks ahead as a dashed amber forecast. Y-axis bounds are
   * widened to always include the consent limit even when readings sit well
   * within range so the operator never loses sight of the threshold.
   */
  const info = CONSENT_LIMITS[param];
  const slope = prediction?.slope_per_minute ?? prediction?.slope;
  const minutesUntil = prediction?.minutes_until_breach ?? prediction?.minutesUntil;

  const chartData = data.map((r, i) => ({
    i,
    value: r.readings?.[param],
    time: r._localTime,
  }));

  if (slope && Number.isFinite(slope)) {
    const last = chartData[chartData.length - 1];
    if (last && Number.isFinite(last.value)) {
      for (let j = 1; j <= 8; j++) {
        chartData.push({
          i: last.i + j,
          predicted: +(last.value + slope * j).toFixed(2),
        });
      }
    }
  }

  const values = chartData
    .map((d) => d.value ?? d.predicted)
    .filter((v) => typeof v === "number" && Number.isFinite(v));
  let yMin = values.length ? Math.floor(Math.min(...values) * 0.92) : 0;
  let yMax = values.length ? Math.ceil(Math.max(...values) * 1.08) : 1;
  if (info.max != null) yMax = Math.max(yMax, Math.ceil(info.max * 1.12));
  if (info.min != null) yMin = Math.min(yMin, Math.floor(info.min * 0.88));

  const lastReading = data.length > 0 ? data[data.length - 1] : null;
  const current = lastReading?.readings?.[param];
  const staleFields = lastReading?._staleFields || [];
  const isStale = staleFields.includes(param);
  const isViolation =
    !isStale &&
    ((info.max != null && current > info.max) || (info.min != null && current < info.min));
  const hasPrediction = prediction && minutesUntil != null;
  const accent = isStale || isViolation ? C.red : hasPrediction ? C.amber : C.cyan;
  const borderColor = isViolation ? C.red : hasPrediction ? C.amber : C.border;
  const currentLabel = isStale
    ? "ERR"
    : typeof current === "number"
      ? current.toFixed(param === "toxicity" ? 3 : 1)
      : "—";

  return (
    <div
      style={{
        background: C.surface,
        borderRadius: 14,
        border: `1px solid ${borderColor}`,
        padding: "16px 18px",
        position: "relative",
        overflow: "hidden",
        transition: "border-color 0.3s",
      }}
    >
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 2,
          background: accent,
          opacity: 0.5,
        }}
      />
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: 6,
        }}
      >
        <div style={{ display: "flex", alignItems: "baseline", gap: 8 }}>
          <span
            style={{
              fontSize: 15,
              fontWeight: 700,
              color: C.text,
              fontFamily: "'JetBrains Mono', monospace",
            }}
          >
            {info.label}
          </span>
          {info.unit && <span style={{ fontSize: 10, color: C.textDim }}>{info.unit}</span>}
        </div>
        <span
          style={{
            fontSize: 24,
            fontWeight: 800,
            color: accent,
            fontFamily: "'JetBrains Mono', monospace",
            fontVariantNumeric: "tabular-nums",
          }}
        >
          {currentLabel}
        </span>
      </div>
      {hasPrediction && (
        <div
          style={{
            fontSize: 11,
            color: C.amber,
            background: C.amberGlow,
            borderRadius: 6,
            padding: "4px 10px",
            marginBottom: 8,
            display: "inline-flex",
            alignItems: "center",
            gap: 4,
            fontWeight: 600,
            fontFamily: "'JetBrains Mono', monospace",
          }}
        >
          <span>⚡</span> Breach in ~{Math.round(minutesUntil)}min
        </div>
      )}
      <ResponsiveContainer width="100%" height={110}>
        <LineChart data={chartData} margin={{ top: 4, right: 4, bottom: 0, left: -24 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={C.border} vertical={false} />
          <YAxis
            domain={[yMin, yMax]}
            tick={{ fontSize: 9, fill: C.textDim, fontFamily: "'JetBrains Mono', monospace" }}
            tickLine={false}
            axisLine={false}
          />
          <XAxis dataKey="i" hide />
          {info.max != null && (
            <ReferenceLine y={info.max} stroke={C.red} strokeDasharray="6 3" strokeWidth={1.5} />
          )}
          {info.min != null && (
            <ReferenceLine y={info.min} stroke={C.red} strokeDasharray="6 3" strokeWidth={1.5} />
          )}
          {info.max != null && (
            <ReferenceLine
              y={info.max * 0.85}
              stroke={C.amber}
              strokeDasharray="3 3"
              strokeWidth={1}
              strokeOpacity={0.5}
            />
          )}
          <Line
            type="monotone"
            dataKey="value"
            stroke={C.cyan}
            strokeWidth={2}
            dot={false}
            isAnimationActive={false}
          />
          <Line
            type="monotone"
            dataKey="predicted"
            stroke={C.amber}
            strokeWidth={2}
            strokeDasharray="5 3"
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
