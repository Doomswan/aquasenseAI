import { useEffect, useState } from "react";

import { API_URL } from "../lib/constants.js";
import { hydrateFromRest } from "../store/alertStore.js";

/*
 * Seeds the persistent alert store from GET /alerts exactly once on mount.
 *
 * Mounted high in the tree (in App.jsx) so reloading the page always restores
 * the server's view of alert history before the websocket begins emitting
 * live deltas. Returns a small status object so callers can show a banner if
 * the seed fetch fails — the live stream will continue regardless.
 */
export function useAlertHistory() {
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    fetch(`${API_URL}/alerts`)
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error(`HTTP ${res.status}`))))
      .then((data) => {
        if (cancelled) return;
        hydrateFromRest(Array.isArray(data?.alerts) ? data.alerts : []);
      })
      .catch((e) => {
        if (!cancelled) setError(e);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return { error };
}
