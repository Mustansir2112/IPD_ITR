import { AlertCircle } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import toast from "react-hot-toast";
import { useNavigate, useParams } from "react-router-dom";

import { resumeSession, teamMode } from "../api/client";
import { DiscoveryChat } from "../components/chat/DiscoveryChat";
import { Footer } from "../components/layout/Footer";
import { Navbar } from "../components/layout/Navbar";
import { AuditLog } from "../components/progress/AuditLog";
import { PhaseTracker } from "../components/progress/PhaseTracker";
import { ConfidenceConfirm } from "../components/results/ConfidenceConfirm";
import { DonationReview } from "../components/results/DonationReview";
import { PresumptiveOptIn } from "../components/results/PresumptiveOptIn";
import { RegimeComparison } from "../components/results/RegimeComparison";
import { Card } from "../components/ui/Card";
import { ProgressBar } from "../components/ui/ProgressBar";
import { Spinner } from "../components/ui/Spinner";
import { phaseLabel } from "../lib/format";
import { useSessionStore } from "../store/useSessionStore";
import { useSessionEvents } from "../hooks/useSessionEvents";

export function ProcessingPage() {
  const navigate = useNavigate();
  const { sessionId: routeSessionId } = useParams<{ sessionId: string }>();
  const [submitting, setSubmitting] = useState(false);

  const adoptSessionId = useSessionStore((s) => s.adoptSessionId);
  const phase = useSessionStore((s) => s.phase);
  const percent = useSessionStore((s) => s.percent);
  const status = useSessionStore((s) => s.status);
  const auditTrail = useSessionStore((s) => s.auditTrail);
  const errors = useSessionStore((s) => s.errors);
  const interruptData = useSessionStore((s) => s.interruptData);
  const interruptId = useSessionStore((s) => s.interruptId);
  const chatHistory = useSessionStore((s) => s.chatHistory);
  const recordAnswer = useSessionStore((s) => s.recordAnswer);
  const markAnswered = useSessionStore((s) => s.markAnswered);

  // The id in the URL is the source of truth, so a refresh mid-filing rejoins
  // the same session instead of dropping the user back at the upload screen.
  useEffect(() => {
    if (routeSessionId) adoptSessionId(routeSessionId);
  }, [routeSessionId, adoptSessionId]);

  useSessionEvents(routeSessionId);

  const submit = useCallback(
    async (userInput: unknown) => {
      if (!routeSessionId) return;
      setSubmitting(true);
      try {
        await resumeSession(routeSessionId, userInput, interruptId);
        markAnswered(interruptId);
        return true;
      } catch (error) {
        // A 409 means this question was already answered, which happens when a
        // reconnect replays a stale interrupt. Nothing is lost, so say so
        // plainly rather than implying the answer failed.
        const status =
          typeof error === "object" && error !== null && "response" in error
            ? (error as { response?: { status?: number } }).response?.status
            : undefined;
        toast.error(
          status === 409
            ? "That question was already answered. Continuing."
            : status === 429 ? "Server busy. Wait a minute and try again."
            : "Could not submit your answer. Please try again.",
        );
      } finally {
        setSubmitting(false);
      }
    },
    [routeSessionId, interruptId, markAnswered],
  );

  const waiting = status === "waiting_for_input" && interruptData !== null;

  return (
    <div className="flex min-h-screen flex-col">
      <Navbar />
      <main className="mx-auto grid w-full max-w-6xl flex-1 items-start gap-6 px-4 py-6 sm:px-6 sm:py-8 lg:grid-cols-[14rem_minmax(0,1fr)_16rem]">
        {/* On a phone the grid collapses to one column, and a thirteen-step
            list above the question would push what the user must answer below
            the fold. So the bar alone leads on small screens and the full step
            list is desktop-only. */}
        <div className="surface p-4 lg:hidden">
          <ProgressBar percent={percent} />
        </div>

        <aside className="hidden lg:sticky lg:top-20 lg:block">
          {/* Sticky: the run takes minutes, and the step list is the only
              reassurance that anything is still happening while the taxpayer
              scrolls the audit log. */}
          <div className="surface max-h-[calc(100vh-6rem)] space-y-5 overflow-y-auto p-4">
            <ProgressBar percent={percent} />
            <PhaseTracker percent={percent} hasError={errors.length > 0} />
          </div>
        </aside>

        <section className="min-w-0 space-y-5">
          {status === "error" ? (
            <Card title="Processing stopped">
              <button className="btn-primary" onClick={() => navigate("/")}>Start a new session</button>
            </Card>
          ) : waiting && interruptData ? (
            <Card>
              {interruptData.type === "deduction_discovery" && (
                <DiscoveryChat
                  interrupt={interruptData}
                  history={chatHistory}
                  submitting={submitting}
                  onAnswer={(answer) => {
                    void submit(answer).then((ok) => { if (ok) recordAnswer(interruptData.question, answer); });
                  }}
                />
              )}

              {interruptData.type === "claim_review" && (
                <Card title="Check eligibility and amounts">
                  <form className="space-y-4 text-sm" onSubmit={event => {
                    event.preventDefault();
                    void submit({action:"confirm", housing_category:new FormData(event.currentTarget).get("housing")});
                  }}>
                    <p>{interruptData.policy} · Confirm each amount was paid, qualifies and appears only once.</p>
                    {interruptData.items.map(item =>
                      <div key={item.label} className="flex justify-between gap-3">
                        <span>{item.label}</span><strong>{typeof item.amount === "number"
                          ? item.amount.toLocaleString("en-IN") : item.amount}</strong>
                      </div>)}
                    {interruptData.housing && (
                      <label className="block">Loan and completion conditions
                        <select required name="housing" defaultValue="" className="mt-2 w-full rounded border p-2">
                          <option value="">Select the applicable case</option>
                          <option value="qualified">Certified purchase or construction completed within five years of borrowing year end</option>
                          <option value="other">Other eligible interest, lower limit</option>
                        </select>
                      </label>
                    )}
                    <button type="submit" disabled={submitting} className="btn-primary w-full">Confirm these facts</button>
                    <button type="button" disabled={submitting} className="btn-secondary w-full"
                      onClick={() => void submit({action:"exclude"})}>Exclude optional claims and keep interest income</button>
                  </form>
                </Card>
              )}
              {interruptData.type === "donation_review" && (
                <DonationReview
                  interrupt={interruptData}
                  submitting={submitting}
                  onAnswer={(answer) => void submit(answer)}
                />
              )}
              {interruptData.type === "regime_selection" && interruptData.policy &&
                <p className="mb-3 text-sm font-semibold">{interruptData.policy.period_label} · {interruptData.policy.legislation}</p>}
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
              subtitle={phaseLabel(phase)}
              actions={<Spinner />}
            >
              <p className="text-sm text-ink-600">{teamMode ? "Your step is queued or running on the host laptop. Keep this tab open. Several PDFs can take a few minutes." : "Progress updates appear as each stage finishes."}</p>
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
        <aside className="min-w-0 lg:sticky lg:top-20"><Card title="Session activity"><AuditLog entries={auditTrail} /></Card></aside>
      </main>
      <Footer />
    </div>
  );
}
