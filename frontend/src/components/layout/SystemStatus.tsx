import { AlertTriangle } from "lucide-react";
import { useEffect, useState } from "react";

import { getHealth, teamMode } from "../../api/client";
import type { HealthResponse } from "../../types";

/** Warns before an upload rather than after a broken run.
 *
 *  This exists because of a real failure: with the local model runtime stopped,
 *  document classification silently fell back to "unknown", a business return
 *  was routed down the salaried track, and the user got a nil return with no
 *  visible cause. Knowing up front is worth a banner. */
export function SystemStatus() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [unreachable, setUnreachable] = useState(false);

  useEffect(() => {
    let cancelled = false;
    getHealth()
      .then((data) => !cancelled && setHealth(data))
      .catch(() => !cancelled && setUnreachable(true));
    return () => {
      cancelled = true;
    };
  }, []);

  if (teamMode) return (
    <div className="mb-4 rounded-lg bg-ink-50 p-4 text-sm text-ink-800">
      <strong>{unreachable ? "Ask the host to check the server." : "Private team test"}</strong>
      <p>Use fictional answers and up to three supplied PDFs. The laptop processes one step at a time.</p>
      <a className="font-semibold underline" href="/team/samples.zip">Download test PDFs and expected results</a>
    </div>
  );

  if (unreachable) {
    return (
      <Banner
        title="The server is not responding"
        detail="Start the backend with python main.py, then reload this page."
      />
    );
  }

  if (health?.status === "demo") return (
    <Banner title="Offline demonstration" detail="Use the bundled examples. Extraction and interview responses are simulated. Tax calculation, choices and downloads run locally." />
  );

  if (!health || health.status === "ok") return null;

  // A decommissioned model is a specific, fixable problem, and saying only
  // "the reasoning service is unavailable" sends the reader to check their
  // network or their key instead of their config.
  const retired = health.retired_models ?? [];
  if (retired.length > 0) {
    return (
      <Banner
        title={`Groq no longer serves ${retired.join(" or ")}`}
        detail="These models were decommissioned by the provider. Update GROQ_LARGE_MODEL and GROQ_FAST_MODEL in config.py to current models, then restart the backend. Your return can still be prepared without them, but deduction discovery and the written explanations will be reduced."
      />
    );
  }

  const down: string[] = [];
  if (!health.ollama) down.push("the local document reader (Ollama)");
  if (!health.groq) down.push("the reasoning service (Groq)");
  if (!health.gemini) down.push("the conversation service (Gemini)");

  if (down.length === 0) return null;

  return (
    <Banner
      title={`Some services are unavailable: ${down.join(", ")}`}
      detail={
        health.ollama === false
          ? "Without the local reader, your documents cannot be identified reliably and your return may be incomplete. Start Ollama before uploading."
          : "Your return can still be prepared, but some steps will be reduced. You may continue."
      }
    />
  );
}

function Banner({ title, detail }: { title: string; detail: string }) {
  return (
    <div
      role="status"
      className="mb-5 flex gap-3 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3"
    >
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
      <div>
        <p className="text-sm font-semibold text-amber-900">{title}</p>
        <p className="mt-0.5 text-xs leading-relaxed text-amber-800">{detail}</p>
      </div>
    </div>
  );
}
