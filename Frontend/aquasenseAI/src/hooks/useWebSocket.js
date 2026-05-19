import { useEffect, useRef } from "react";

import { MAX_RECONNECT_DELAY_MS, MAX_VISIBLE_RECONNECT_ATTEMPTS } from "../lib/constants.js";

/*
 * Generic websocket connection with exponential-backoff reconnect.
 *
 * Maintains one socket to `url`. On close or constructor failure schedules a
 * reconnect with jittered backoff capped at MAX_RECONNECT_DELAY_MS. After
 * MAX_VISIBLE_RECONNECT_ATTEMPTS consecutive failures the mode flips to
 * "disconnected" but the loop keeps retrying so recovery is automatic once
 * the backend returns. All consumer behaviour is surfaced through the
 * onMessage / onModeChange / onReconnect / onParseError callbacks — this
 * hook owns no UI state.
 */
export function useWebSocket({ url, onMessage, onModeChange, onReconnect, onParseError }) {
  const handlers = useRef({ onMessage, onModeChange, onReconnect, onParseError });
  handlers.current = { onMessage, onModeChange, onReconnect, onParseError };

  useEffect(() => {
    let cancelled = false;
    let ws = null;
    let attempts = 0;
    let reconnectTimer = null;
    let currentMode = null;

    function setMode(next) {
      if (currentMode === next) return false;
      currentMode = next;
      handlers.current.onModeChange?.(next);
      return true;
    }

    function scheduleReconnect() {
      if (cancelled || reconnectTimer) return;
      // Jitter ±150ms to avoid synchronised reconnects across multiple tabs.
      const delay = Math.min(MAX_RECONNECT_DELAY_MS, 1000 * 2 ** attempts) + (Math.random() - 0.5) * 300;
      attempts += 1;
      const nextMode = attempts > MAX_VISIBLE_RECONNECT_ATTEMPTS ? "disconnected" : "reconnecting";
      setMode(nextMode);
      reconnectTimer = setTimeout(() => {
        reconnectTimer = null;
        connect();
      }, Math.max(0, delay));
    }

    function connect() {
      if (cancelled) return;
      try {
        ws = new WebSocket(url);
      } catch (e) {
        console.error("Websocket constructor failed:", e);
        scheduleReconnect();
        return;
      }

      ws.onopen = () => {
        if (cancelled) return;
        const wasAway = attempts > 0;
        attempts = 0;
        if (reconnectTimer) {
          clearTimeout(reconnectTimer);
          reconnectTimer = null;
        }
        const transitioned = setMode("live");
        if (wasAway && transitioned) handlers.current.onReconnect?.();
      };

      ws.onmessage = (event) => {
        let data;
        try {
          data = JSON.parse(event.data);
        } catch (e) {
          console.error("Parse error:", e);
          handlers.current.onParseError?.(e);
          // Briefly mark the stream as degraded; the next clean payload will restore live.
          if (currentMode === "live") setMode("degraded");
          return;
        }
        handlers.current.onMessage?.(data);
      };

      // onerror fires before onclose for socket-level failures; onclose handles the reconnect.
      ws.onerror = () => {};
      ws.onclose = () => {
        if (!cancelled) scheduleReconnect();
      };
    }

    connect();

    return () => {
      cancelled = true;
      if (reconnectTimer) {
        clearTimeout(reconnectTimer);
        reconnectTimer = null;
      }
      if (ws) {
        ws.onopen = null;
        ws.onmessage = null;
        ws.onerror = null;
        ws.onclose = null;
        try { ws.close(); } catch (e) { /* ignore */ }
        ws = null;
      }
    };
  }, [url]);
}
