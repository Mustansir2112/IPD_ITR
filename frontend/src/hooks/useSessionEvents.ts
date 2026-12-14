import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { eventsUrl, teamMode } from "../api/client";
import { useSessionStore } from "../store/useSessionStore";
import type { SessionEvent } from "../types";

export function useSessionEvents(routeSessionId: string | undefined) {
  const navigate = useNavigate();
  const updateFromSSE = useSessionStore((s) => s.updateFromSSE);
  useEffect(() => {
    if (!routeSessionId) {
      navigate("/", { replace: true });
      return;
    }

    // Quick Tunnels do not transport SSE. Read the same durable snapshot
    // until the user changes pages, including while a question is pending.
    if (teamMode) {
      let disposed = false;
      let failures = 0;
      let timer: ReturnType<typeof setTimeout>;
      const controller = new AbortController();
      const poll = async () => {
        try {
          const response = await fetch(`/api/sessions/${encodeURIComponent(routeSessionId)}/progress`, {
            cache: "no-store", signal: AbortSignal.any([controller.signal, AbortSignal.timeout(12000)]),
          });
          if (response.status === 401) { window.location.replace("/"); return; }
          if (!response.ok) throw new Error("Cannot read session");
          const event: SessionEvent = await response.json();
          if (disposed) return;
          failures = 0;
          updateFromSSE(event);
          if (event.status === "error") return;
          if (event.status === "complete" || event.status === "blocked") {
            navigate(`/results/${routeSessionId}`, { replace: true });
            return;
          }
        } catch {
          if (disposed) return;
          if (++failures >= 5) {
            updateFromSSE({ status: "error", phase: "error", percent: 0, audit_trail: [],
              errors: ["Connection lost. Reload to reconnect to this session."],
              interrupt_data: null, interrupt_id: null });
            return;
          }
        }
        timer = setTimeout(poll, 2000 * (1 + failures));
      };
      void poll();
      return () => { disposed = true; clearTimeout(timer); controller.abort(); };
    }

    // The server holds the stream open across an interrupt, so a single
    // EventSource covers the whole session. The browser reconnects on its own
    // if the connection drops, and the server re-sends current state on
    // connect, so no manual retry is needed here.
    const source = new EventSource(eventsUrl(routeSessionId));

    let reconnectTimer: ReturnType<typeof setTimeout> | undefined;
    source.onopen = () => { clearTimeout(reconnectTimer); reconnectTimer = undefined; };
    source.onmessage = (message) => {
      const event = JSON.parse(message.data) as SessionEvent;
      updateFromSSE(event);
      if (event.status === "error") source.close();
      if (event.status === "complete" || event.status === "blocked") {
        source.close();
        navigate(`/results/${routeSessionId}`, { replace: true });
      }
    };

    source.onerror = () => {
      const disconnected = () => {
        source.close();
        updateFromSSE({ status: "error", phase: "error", percent: 0, audit_trail: [],
          errors: ["Session unavailable. Reload to reconnect or start a new session."],
          interrupt_data: null, interrupt_id: null });
      };
      if (source.readyState === EventSource.CLOSED) disconnected();
      else reconnectTimer ??= setTimeout(disconnected, 15000);
    };

    return () => { clearTimeout(reconnectTimer); source.close(); };
  }, [routeSessionId, navigate, updateFromSSE]);

}
