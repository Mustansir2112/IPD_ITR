import { AlertCircle } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import toast from "react-hot-toast";
import { useNavigate } from "react-router-dom";

import { eventsUrl, resumeSession } from "../api/client";
import { DiscoveryChat } from "../components/chat/DiscoveryChat";
import { Footer } from "../components/layout/Footer";
import { Navbar } from "../components/layout/Navbar";
import { AuditLog } from "../components/progress/AuditLog";
import { PhaseTracker } from "../components/progress/PhaseTracker";
import { ConfidenceConfirm } from "../components/results/ConfidenceConfirm";
import { PresumptiveOptIn } from "../components/results/PresumptiveOptIn";
import { RegimeComparison } from "../components/results/RegimeComparison";
import { Card } from "../components/ui/Card";
import { ProgressBar } from "../components/ui/ProgressBar";
import { Spinner } from "../components/ui/Spinner";
import { useSessionStore } from "../store/useSessionStore";
import type { SessionEvent } from "../types";

export function ProcessingPage() {
  const navigate = useNavigate();
  const [submitting, setSubmitting] = useState(false);

  const sessionId = useSessionStore((s) => s.sessionId);
  const phase = useSessionStore((s) => s.phase);
  const percent = useSessionStore((s) => s.percent);
  const status = useSessionStore((s) => s.status);
  const auditTrail = useSessionStore((s) => s.auditTrail);
  const errors = useSessionStore((s) => s.errors);
  const interruptData = useSessionStore((s) => s.interruptData);
  const interruptId = useSessionStore((s) => s.interruptId);
  const chatHistory = useSessionStore((s) => s.chatHistory);
  const updateFromSSE = useSessionStore((s) => s.updateFromSSE);
  const recordAnswer = useSessionStore((s) => s.recordAnswer);
  const markAnswered = useSessionStore((s) => s.markAnswered);

  useEffect(() => {
    if (!sessionId) {
      navigate("/");
      return;
    }

    // The server holds the stream open across an interrupt, so a single
    // EventSource covers the whole session. The browser reconnects on its own
    // if the connection drops, and the server re-sends current state on
    // connect, so no manual retry is needed here.
    const source = new EventSource(eventsUrl(sessionId));

    source.onmessage = (message) => {
      const event = JSON.parse(message.data) as SessionEvent;
      updateFromSSE(event);
      if (event.status === "complete") {
        source.close();
        navigate("/results");
      }
    };

    source.onerror = () => {
      // EventSource retries by itself; only a closed socket is terminal.
      if (source.readyState === EventSource.CLOSED) {
        toast.error("Lost connection to the server.");
      }
    };

    return () => source.close();
  }, [sessionId, navigate, updateFromSSE]);

  const submit = useCallback(
    async (userInput: unknown) => {
      if (!sessionId) return;
      setSubmitting(true);
      try {
        await resumeSession(sessionId, userInput, interruptId);
        markAnswered(interruptId);
      } catch {
        toast.error("Could not submit your answer. Please try again.");
      } finally {
        setSubmitting(false);
      }
    },
    [sessionId, interruptId, markAnswered],
  );

  const waiting = status === "waiting_for_input" && interruptData !== null;

  return (
    <div className="flex min-h-screen flex-col">
      <Navbar />
      <main className="mx-auto grid w-full max-w-6xl flex-1 gap-6 px-6 py-8 lg:grid-cols-[260px_1fr]">
        <aside className="space-y-5">
          <ProgressBar percent={percent} />
          <PhaseTracker percent={percent} hasError={errors.length > 0} />
        </aside>

        <section className="min-w-0 space-y-5">
          {waiting && interruptData ? (
            <Card>
              {interruptData.type === "deduction_discovery" && (
                <DiscoveryChat
                  interrupt={interruptData}
                  history={chatHistory}
                  submitting={submitting}
                  onAnswer={(answer) => {
                    recordAnswer(interruptData.question, answer);
                    void submit(answer);
                  }}
                />
              )}

              {interruptData.type === "regime_selection" && (
                <RegimeComparison
                  recommendedRegime={interruptData.recommended_regime}
                  recommendationReason={interruptData.recommendation_reason}
                  estimatedSaving={interruptData.estimated_saving}
                  oldSummary={interruptData.old_regime_summary}
                  newSummary={interruptData.new_regime_summary}
                  submitting={submitting}
                  onConfirm={(regime) =>
                    void submit({ chosen_regime: regime, accepted_suggestions: [] })
                  }
                />
              )}

              {interruptData.type === "confidence_confirmation" && (
                <ConfidenceConfirm
                  interrupt={interruptData}
                  submitting={submitting}
                  onConfirm={(corrections) => void submit(corrections)}
                />
              )}

              {interruptData.type === "presumptive_opt_in" && (
                <PresumptiveOptIn
                  interrupt={interruptData}
                  submitting={submitting}
                  onDecide={(optIn) => void submit({ opt_in: optIn })}
                />
              )}
            </Card>
          ) : (
            <Card
              title="Working on your return"
              subtitle={phase.replace(/_/g, " ")}
              actions={<Spinner />}
            >
              <AuditLog entries={auditTrail} />
            </Card>
          )}

          {errors.length > 0 && (
            <Card title="Issues encountered">
              <ul className="space-y-2">
                {errors.map((error, index) => (
                  <li key={index} className="flex gap-2 text-xs text-payable-text">
                    <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                    {error}
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </section>
      </main>
      <Footer />
    </div>
  );
}
