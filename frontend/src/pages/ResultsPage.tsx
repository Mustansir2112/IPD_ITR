import { AlertCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import { getResults, reopenDonationReview } from "../api/client";
import { Footer } from "../components/layout/Footer";
import { Navbar } from "../components/layout/Navbar";
import { DownloadButtons } from "../components/results/DownloadButtons";
import { OptimizationPanel } from "../components/results/OptimizationPanel";
import { RegimeComparison } from "../components/results/RegimeComparison";
import { TaxBreakdown } from "../components/results/TaxBreakdown";
import { ValidationFlags } from "../components/results/ValidationFlags";
import { Badge } from "../components/ui/Badge";
import { Card } from "../components/ui/Card";
import { Spinner } from "../components/ui/Spinner";
import { formatINR, positionLabel, positionOf, regimeLabel, titleCase } from "../lib/format";
import { useSessionStore } from "../store/useSessionStore";

export function ResultsPage() {
  const navigate = useNavigate();
  const { sessionId } = useParams<{ sessionId: string }>();
  const adoptSessionId = useSessionStore((s) => s.adoptSessionId);
  const results = useSessionStore((s) => s.results);
  const updateFromResults = useSessionStore((s) => s.updateFromResults);
  const [loading, setLoading] = useState(!results);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [reopening, setReopening] = useState(false);
  const setSessionId = useSessionStore((s) => s.setSessionId);

  async function reviewDonation() {
    if (!sessionId || reopening) return;
    setReopening(true);
    try {
      await reopenDonationReview(sessionId);
      setSessionId(sessionId);
      navigate(`/processing/${sessionId}`, { replace: true });
    } catch {
      setLoadError("Could not reopen the donation review. Refresh to check the session.");
      setReopening(false);
    }
  }

  useEffect(() => {
    if (sessionId) adoptSessionId(sessionId);
  }, [sessionId, adoptSessionId]);

  useEffect(() => {
    if (!sessionId) {
      navigate("/", { replace: true });
      return;
    }
    let cancelled = false;
    setLoadError(null);
    getResults(sessionId)
      .then((data) => {
        if (cancelled) return;
        updateFromResults(data);
        if (!data.final_outputs_ready && data.status !== "blocked") {
          // Reached here before the graph finished -- most often a bookmarked
          // link opened mid-run. Send them back to watch it complete.
          navigate(`/processing/${sessionId}`, { replace: true });
        }
      })
      .catch((error) => {
        if (cancelled) return;
        const status =
          typeof error === "object" && error !== null && "response" in error
            ? (error as { response?: { status?: number } }).response?.status
            : undefined;
        setLoadError(
          status === 404
            ? "This session no longer exists. Start a new session to prepare another draft."
            : "Could not load your results. Check that the backend is running.",
        );
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [sessionId, navigate, updateFromResults]);

  if (loadError) {
    return (
      <div className="flex min-h-screen flex-col">
        <Navbar />
        <main className="mx-auto flex w-full max-w-xl flex-1 items-center px-6">
          <div className="w-full rounded-xl border border-payable-border bg-payable-bg p-6 text-center shadow-lift">
            <p className="text-sm font-semibold text-payable-text">
              Your results could not be loaded
            </p>
            <p className="mt-2 text-sm leading-relaxed text-payable-text/90">{loadError}</p>
            <button
              type="button"
              onClick={() => navigate("/")}
              className="btn-primary mt-4"
            >
              Start a new filing
            </button>
          </div>
        </main>
        <Footer />
      </div>
    );
  }

  if (loading || !results || results.session_id !== sessionId || (!results.final_outputs_ready && results.status !== "blocked")) {
    return (
      <div className="flex min-h-screen flex-col">
        <Navbar />
        <main className="flex flex-1 items-center justify-center gap-2 text-sm text-ink-500">
          <Spinner />
          Loading your return
        </main>
        <Footer />
      </div>
    );
  }

  if (results.status === "blocked" || results.validation_flags.some((flag) => flag.severity === "error")) {
    return (
      <div className="flex min-h-screen flex-col">
        <Navbar />
        <main className="mx-auto w-full max-w-2xl flex-1 space-y-5 px-4 py-8">
          <div className="rounded-xl border border-payable-border bg-payable-bg p-5">
            <div className="flex items-center gap-3 text-payable-text">
              <AlertCircle size={18} aria-hidden="true" />
              <h1 className="text-lg font-semibold">Validation blocked the draft</h1>
            </div>
            <p className="mt-2 text-sm text-ink-700">
              {results.can_review_donation
                ? `Review the donation in this session. You can also continue without a Section ${results.policy?.sections.donations ?? "80G"} claim.`
                : "Review the issues below and start a new session with the corrected information."}
            </p>
          </div>
          <Card title="Validation checks"><ValidationFlags flags={results.validation_flags} /></Card>
          {results.can_review_donation ? (
            <button className="btn-primary" disabled={reopening} onClick={reviewDonation}>
              {reopening ? "Opening review…" : "Review donation"}
            </button>
          ) : (
            <button className="btn-primary" onClick={() => navigate("/")}>Start a new session</button>
          )}
        </main>
        <Footer />
      </div>
    );
  }

  const breakdown = results.final_tax_breakdown;
  const position = positionOf(breakdown?.net_payable_or_refund);
  const headlineAmount = Math.abs(breakdown?.net_payable_or_refund ?? 0);

  return (
    <div className="flex min-h-screen flex-col">
      <Navbar pan={results.user_pan} />
      <main className="mx-auto w-full max-w-6xl flex-1 space-y-5 px-4 py-6 sm:px-6 sm:py-8">
        <section
          className={`overflow-hidden rounded-xl border shadow-lift ${
            position === "payable"
              ? "border-payable-border bg-payable-bg"
              : position === "refund"
                ? "border-refund-border bg-refund-bg"
                : "border-ink-200 bg-white"
          }`}
        >
          <div className="flex flex-wrap items-end justify-between gap-6 px-5 py-5 sm:px-6 sm:py-6">
            <div className="min-w-0">
              <h1 className="text-xl font-semibold tracking-tight text-ink-900">
                Your draft computation is ready
              </h1>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                {results.policy && <Badge>{results.policy.period_label} · {results.policy.legislation}</Badge>}
                {results.itr_form_type && (
                  <Badge tone="info">Illustrative {results.itr_form_type}</Badge>
                )}
                <Badge>{regimeLabel(results.user_chosen_regime)}</Badge>
                {results.taxpayer_type && (
                  <Badge>{titleCase(results.taxpayer_type)}</Badge>
                )}
              </div>
            </div>

            <div className="text-right">
              <p
                className={`eyebrow ${
                  position === "payable"
                    ? "text-payable-text"
                    : position === "refund"
                      ? "text-refund-text"
                      : "text-ink-500"
                }`}
              >
                {positionLabel(position)}
              </p>
              <p
                className={`tabular mt-1 text-display font-semibold ${
                  position === "payable"
                    ? "text-payable-text"
                    : position === "refund"
                      ? "text-refund-text"
                      : "text-ink-900"
                }`}
              >
                {formatINR(headlineAmount)}
              </p>
            </div>
          </div>
        </section>

        <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_21rem] lg:items-start">
          {/* Main column: the figures and the reasoning behind them. */}
          <div className="space-y-5">
        {breakdown && (
          <Card
            title="Tax computation"
            subtitle={`Computed under the ${regimeLabel(results.user_chosen_regime)}`}
          >
            <TaxBreakdown breakdown={breakdown} />
          </Card>
        )}

        {results.old_regime && results.new_regime && results.recommended_regime && (
          <Card title="How the two regimes compared">
            <RegimeComparison
              readOnly
              recommendedRegime={results.recommended_regime}
              recommendationReason={results.recommendation_reason ?? ""}
              oldSummary={results.old_regime}
              newSummary={results.new_regime}
              chosenRegime={results.user_chosen_regime}
            />
          </Card>
        )}

        {results.policy && (
          <details className="surface p-4 text-sm">
            <summary className="cursor-pointer font-semibold text-accent-700">Policy and official references</summary>
            <p className="mt-3">{results.policy.policy_id} · {results.policy.legislation}</p>
            <p>New regime section {results.policy.sections.new_regime} · Rebate section {results.policy.sections.rebate}</p>
            {results.policy.sources.map(url =>
              <a key={url} className="mt-2 block break-all text-xs text-accent-700 underline" href={url} target="_blank" rel="noreferrer">{url}</a>
            )}
          </details>
        )}
        <Card title="Deduction planning estimates">
          <OptimizationPanel
            suggestions={results.optimization_suggestions}
            accepted={results.user_accepted_suggestions}
          />
        </Card>
          </div>

          {/* Sidebar: what to do next, and the evidence. Sticky so the
              downloads stay reachable while the taxpayer reads the figures. */}
          <div className="space-y-5 lg:sticky lg:top-20">
            {sessionId && results.final_outputs_ready && (
              <Card title="Download your documents" emphasis>
                <DownloadButtons sessionId={sessionId} />
              </Card>
            )}

            <Card title="Validation checks">
              <ValidationFlags flags={results.validation_flags} />
            </Card>

            <Card title="How this was worked out" subtitle="Every decision, in order">
              <ol className="max-h-72 space-y-1.5 overflow-y-auto pr-1">
                {results.audit_trail.map((entry, index) => (
                  <li
                    key={index}
                    className="flex gap-2 text-xs leading-relaxed text-ink-700"
                  >
                    <span className="tabular shrink-0 text-ink-400">{index + 1}</span>
                    {entry}
                  </li>
                ))}
              </ol>
            </Card>
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
}
