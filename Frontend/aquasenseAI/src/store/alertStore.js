import { useSyncExternalStore } from "react";

/*
 * Module-level store for persistent alert history. The list is newest-first and
 * deduped by backend-assigned monotonic id. Local-only alerts (websocket
 * lifecycle events, malformed-payload warnings) use string ids prefixed with
 * "local-" and are kept in the same list so the UI can render them inline; they
 * are never persisted server-side.
 */
const initialState = { alerts: [], hydrated: false };

let state = initialState;
const seenIds = new Set();
const listeners = new Set();

function emit() {
  for (const listener of listeners) listener();
}

export function subscribe(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function getSnapshot() {
  return state;
}

function dedupeAndAdmit(incoming) {
  /*
   * Filter incoming backend alerts down to those whose ids haven't been seen.
   * Returns the admitted list and mutates the seenIds set as a side effect.
   * Records without a numeric id are dropped — those should come from
   * addLocalAlert which assigns its own string id.
   */
  const fresh = [];
  for (const alert of incoming) {
    if (typeof alert?.id !== "number") continue;
    if (seenIds.has(alert.id)) continue;
    seenIds.add(alert.id);
    fresh.push(alert);
  }
  return fresh;
}

export function hydrateFromRest(alerts) {
  /*
   * Seed the store from GET /alerts on mount. Backend returns newest-first.
   * Any client-side local alerts already in state are kept at the top so they
   * don't appear to vanish if hydrate races with a reconnect event.
   */
  if (!Array.isArray(alerts)) return;
  const fresh = dedupeAndAdmit(alerts);
  const locals = state.alerts.filter((a) => typeof a.id === "string");
  state = { ...state, alerts: [...locals, ...fresh], hydrated: true };
  emit();
}

export function ingestBackendAlerts(alerts) {
  /*
   * Append new flat alerts received over the websocket (`payload.new_alerts`).
   * Dedupe by id so a reconnect that replays existing entries cannot duplicate
   * the feed. No-op when nothing new is admitted.
   */
  if (!Array.isArray(alerts) || alerts.length === 0) return;
  const fresh = dedupeAndAdmit(alerts);
  if (fresh.length === 0) return;
  state = { ...state, alerts: [...fresh, ...state.alerts] };
  emit();
}

export function addLocalAlert(type, message) {
  /*
   * Insert a client-side-only alert (e.g. websocket reconnect, malformed
   * payload). String ids prevent these from ever colliding with backend ids
   * and mark them as non-persistent in the UI.
   */
  const alert = {
    id: `local-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    timestamp: new Date().toISOString(),
    facility_id: null,
    type,
    severity: type,
    parameter: null,
    message,
    value: null,
    limit: null,
    minutes_until: null,
    local: true,
  };
  state = { ...state, alerts: [alert, ...state.alerts] };
  emit();
}

export function useAlertStore(selector) {
  return useSyncExternalStore(subscribe, () => selector(state));
}
