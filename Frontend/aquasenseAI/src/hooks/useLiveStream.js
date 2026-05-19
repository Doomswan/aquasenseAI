import { WS_URL } from "../lib/constants.js";
import { parameterLabel } from "../lib/format.js";
import { addLocalAlert, ingestBackendAlerts } from "../store/alertStore.js";
import { pushReading, setConnectionMode } from "../store/liveStore.js";
import { useWebSocket } from "./useWebSocket.js";

/*
 * Wires the live websocket to the module-level stores.
 *
 * Each incoming payload is validated and merged into the live store, then any
 * backend `new_alerts` are id-deduped into the alert store. Stale-field events,
 * websocket lifecycle transitions, and parse errors synthesise client-side
 * alerts that live alongside the persistent backend alerts but never round-trip
 * to the server.
 */
export function useLiveStream() {
  useWebSocket({
    url: WS_URL,
    onMessage: (data) => {
      const { stale } = pushReading(data);
      if (Array.isArray(data.new_alerts) && data.new_alerts.length > 0) {
        ingestBackendAlerts(data.new_alerts);
      }
      if (stale.length > 0) {
        const labels = stale.map(parameterLabel).join(", ");
        addLocalAlert("VIOLATION", `Malformed reading: ${labels} — showing last known values`);
      }
    },
    onModeChange: (mode) => {
      const changed = setConnectionMode(mode);
      if (!changed) return;
      if (mode === "reconnecting") {
        addLocalAlert("WARNING", "Websocket disconnected — reconnecting");
      } else if (mode === "disconnected") {
        addLocalAlert("VIOLATION", "Websocket disconnected — backend unreachable");
      }
    },
    onReconnect: () => {
      addLocalAlert("INFO", "Websocket reconnected — live data resumed");
    },
    onParseError: () => {
      addLocalAlert("VIOLATION", "Malformed JSON payload received");
    },
  });
}
