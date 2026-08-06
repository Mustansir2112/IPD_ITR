import { useEffect, useState } from "react";
import toast from "react-hot-toast";
import { useNavigate } from "react-router-dom";

import { getResults } from "../api/client";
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
  const sessionId = useSessionStore((s) => s.sessionId);
  const results = useSessionStore((s) => s.results);
  const updateFromResults = useSessionStore((s) => s.updateFromResults);
  const [loading, setLoading] = useState(!results);

  useEffect(() => {
    if (!sessionId) {
      navigate("/");
      return;
    }
    let cancelled = false;
    getResults(sessionId)
      .then((data) => {
        if (!cancelled) updateFromResults(data);
      })
      .catch(() => toast.error("Could not load your results."))
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [sessionId, navigate, updateFromResults]);

  if (loading || !results) {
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

  const breakdown = results.final_tax_breakdown;
  const position = positionOf(breakdown?.net_payable_or_refund);
  const headlineAmount = Math.abs(breakdown?.net_payable_or_refund ?? 0);

  return (
    <div className="flex min-h-screen flex-col">
      <Navbar pan={results.user_pan} />
      <main className="mx-auto w-full max-w-5xl flex-1 space-y-5 px-6 py-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-ink-900">
              Your return is ready
            </h1>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              {results.itr_form_type && <Badge tone="info">{results.itr_form_type}</Badge>}
              <Badge>{regimeLabel(results.user_chosen_regime)}</Badge>
              {results.taxpayer_type && (
                <Badge>{titleCase(results.taxpayer_type)}</Badge>
              )}
            </div>
          </div>

          <div
            className={`rounded-lg border px-5 py-3 text-right ${
              position === "payable"
                ? "border-payable-border bg-payable-bg"
                : position === "refund"
                  ? "border-refund-border bg-refund-bg"
                  : "border-ink-200 bg-white"
            }`}
          >
            <p
              className={`text-xs font-medium ${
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
              className={`tabular text-2xl font-semibold ${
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

        {sessionId && (
          <Card title="Download your documents">
            <DownloadButtons sessionId={sessionId} />
          </Card>
        )}

        {breakdown && (
          <Card
            title="Tax computation"
            subtitle={`Filed under the ${regimeLabel(results.user_chosen_regime)}`}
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

        <Card title="Ways to pay less tax next year">
          <OptimizationPanel
            suggestions={results.optimization_suggestions}
            accepted={results.user_accepted_suggestions}
          />
        </Card>

        <Card title="Validation checks">
          <ValidationFlags flags={results.validation_flags} />
        </Card>

        <Card title="How this was worked out" subtitle="Every decision, in order">
          <ol className="max-h-72 space-y-1.5 overflow-y-auto pr-1">
            {results.audit_trail.map((entry, index) => (
              <li key={index} className="flex gap-2 text-xs leading-relaxed text-ink-700">
                <span className="tabular shrink-0 text-ink-300">{index + 1}</span>
                {entry}
              </li>
            ))}
          </ol>
        </Card>
      </main>
      <Footer />
    </div>
  );
}
