import { useCallback, useEffect, useRef, useState } from "react";

import { API_URL } from "../lib/constants.js";
import { addLocalAlert } from "../store/alertStore.js";

/*
 * Handles the compliance-report generate-and-poll flow.
 *
 * triggerReport POSTs /reports/generate, then polls /reports/{id} every 2s
 * until the status leaves PENDING. Completion and failure surface as local
 * alerts and as `reportState` for the Reports view. The interval is always
 * cleared on unmount and on each new trigger to prevent stale pollers.
 */
export function useReportGeneration() {
  const [reportState, setReportState] = useState({ status: "idle", id: null, error: null });
  const pollRef = useRef(null);

  const stopPolling = useCallback(() => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }, []);

  const pollReport = useCallback((id) => {
    stopPolling();
    pollRef.current = setInterval(async () => {
      try {
        const res = await fetch(`${API_URL}/reports/${id}`);
        if (!res.ok) return;
        const data = await res.json();
        if (data.status === "COMPLETED") {
          stopPolling();
          setReportState({ status: "completed", id: data.id, error: null });
          addLocalAlert("INFO", `Report #${data.id} ready for download.`);
        } else if (data.status === "FAILED") {
          stopPolling();
          setReportState({
            status: "failed",
            id: data.id,
            error: data.error_message || "Unknown error",
          });
          addLocalAlert("WARNING", `Report #${data.id} failed to generate.`);
        }
      } catch (e) {
        console.error("Report poll failed:", e);
      }
    }, 2000);
  }, [stopPolling]);

  const triggerReport = useCallback(async () => {
    try {
      setReportState({ status: "generating", id: null, error: null });
      const res = await fetch(`${API_URL}/reports/generate`, { method: "POST" });
      if (!res.ok) {
        setReportState({ status: "failed", id: null, error: `HTTP ${res.status}` });
        addLocalAlert("WARNING", `Report request failed (HTTP ${res.status}).`);
        return;
      }
      const data = await res.json();
      setReportState({ status: "generating", id: data.id, error: null });
      pollReport(data.id);
    } catch (e) {
      console.error("Report trigger failed:", e);
      setReportState({ status: "failed", id: null, error: "Backend unreachable" });
      addLocalAlert("WARNING", "Report trigger failed: backend unreachable.");
    }
  }, [pollReport]);

  useEffect(() => () => stopPolling(), [stopPolling]);

  return { reportState, triggerReport };
}
