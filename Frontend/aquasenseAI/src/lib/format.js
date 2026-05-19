import { CONSENT_LIMITS } from "./constants.js";

export function formatClockTime(date = new Date()) {
  return date.toLocaleTimeString("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

export function formatTimestamp(iso) {
  /*
   * Render a backend ISO timestamp as HH:MM:SS for the alert feed. Falls back to
   * the raw string when parsing fails so the UI never blanks an event row.
   */
  if (!iso) return "";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return String(iso);
  return formatClockTime(parsed);
}

export function parameterLabel(parameter) {
  return CONSENT_LIMITS[parameter]?.label || parameter || "—";
}
