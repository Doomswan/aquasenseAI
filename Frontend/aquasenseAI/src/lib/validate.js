import { CONSENT_LIMITS } from "./constants.js";

export const VALID_STATUSES = new Set(["COMPLIANT", "WARNING", "VIOLATION"]);

export function validateReadings(rawReadings, prevReadings) {
  /*
   * Filters one raw readings object against the CONSENT_LIMITS keys. Numeric finite
   * values pass through; anything else (missing, null, NaN, string) is substituted
   * with the previous tick's value and the field name is recorded in `stale` so the
   * UI can flag it. Ensures one bad field never discards a whole payload.
   */
  const stale = [];
  const clean = {};
  for (const key of Object.keys(CONSENT_LIMITS)) {
    const v = rawReadings?.[key];
    if (typeof v === "number" && Number.isFinite(v)) {
      clean[key] = v;
    } else {
      stale.push(key);
      clean[key] = prevReadings?.[key];
    }
  }
  return { clean, stale };
}
