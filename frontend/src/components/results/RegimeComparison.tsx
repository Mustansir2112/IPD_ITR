import { CheckCircle2, Sparkles } from "lucide-react";
import { useState } from "react";

import { formatINR, regimeLabel } from "../../lib/format";
import type { Regime, TaxBreakdown } from "../../types";
import { Badge } from "../ui/Badge";
import { Spinner } from "../ui/Spinner";

function RegimeCard({
  regime,
  summary,
  recommended,
  selected,
  onSelect,
  readOnly,
}: {
  regime: Regime;
  summary: Partial<TaxBreakdown>;
  recommended: boolean;
  selected: boolean;
  onSelect?: () => void;
  readOnly: boolean;
}) {
  const rows: [string, number | undefined][] = [
    ["Taxable income", summary.taxable_income],
    ["Total deductions", summary.total_deductions],
    ["Tax liability", summary.total_tax_liability],
  ];

  return (
    <div
      className={`rounded-lg border p-4 transition-colors ${
        selected ? "border-ink-700 bg-white ring-1 ring-ink-700" : "border-ink-200 bg-white"
      }`}
    >
      <div className="mb-3 flex items-center justify-between">
        <h3 className="text-sm font-semibold text-ink-900">{regimeLabel(regime)}</h3>
        {recommended && <Badge tone="refund">Recommended</Badge>}
      </div>

      <dl className="space-y-1.5">
        {rows.map(([label, value]) => (
          <div key={label} className="flex items-baseline justify-between">
            <dt className="text-xs text-ink-500">{label}</dt>
            <dd className="tabular text-sm text-ink-900">{formatINR(value)}</dd>
          </div>
        ))}
      </dl>

      {!readOnly && (
        <button
          type="button"
          onClick={onSelect}
          className={`mt-4 w-full rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors ${
            selected
              ? "border-ink-700 bg-ink-700 text-white"
              : "border-ink-200 text-ink-700 hover:border-ink-300 hover:bg-ink-50"
          }`}
        >
          {selected ? "Selected" : recommended ? "Select" : "Override with this"}
        </button>
      )}
    </div>
  );
}

export function RegimeComparison({
  recommendedRegime,
  recommendationReason,
  estimatedSaving,
  oldSummary,
  newSummary,
  onConfirm,
  submitting = false,
  readOnly = false,
  chosenRegime = null,
}: {
  recommendedRegime: Regime;
  recommendationReason: string;
  estimatedSaving?: number;
  oldSummary: Partial<TaxBreakdown>;
  newSummary: Partial<TaxBreakdown>;
  onConfirm?: (regime: Regime) => void;
  submitting?: boolean;
  readOnly?: boolean;
  chosenRegime?: Regime | null;
}) {
  // Pre-selected to the recommendation: the user confirms a decision that has
  // already been made for them, rather than choosing blind between two numbers.
  const [selected, setSelected] = useState<Regime>(chosenRegime ?? recommendedRegime);
  const active = readOnly ? (chosenRegime ?? recommendedRegime) : selected;

  return (
    <div>
      <div className="mb-4 flex gap-3 rounded-lg border border-refund-border bg-refund-bg px-4 py-3">
        <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-refund-text" aria-hidden="true" />
        <div>
          <p className="text-sm font-semibold text-refund-text">
            We recommend the {regimeLabel(recommendedRegime)}
            {estimatedSaving && estimatedSaving > 0
              ? ` — you save ${formatINR(estimatedSaving)}`
              : ""}
          </p>
          <p className="mt-1 text-xs leading-relaxed text-refund-text/90">
            {recommendationReason}
          </p>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <RegimeCard
          regime="old"
          summary={oldSummary}
          recommended={recommendedRegime === "old"}
          selected={active === "old"}
          onSelect={() => setSelected("old")}
          readOnly={readOnly}
        />
        <RegimeCard
          regime="new"
          summary={newSummary}
          recommended={recommendedRegime === "new"}
          selected={active === "new"}
          onSelect={() => setSelected("new")}
          readOnly={readOnly}
        />
      </div>

      {!readOnly && onConfirm && (
        <>
          {selected !== recommendedRegime && (
            <p className="mt-3 rounded border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
              You are overriding the recommendation. Filing under the{" "}
              {regimeLabel(selected)} will cost you more tax than the{" "}
              {regimeLabel(recommendedRegime)}.
            </p>
          )}
          <button
            type="button"
            onClick={() => onConfirm(selected)}
            disabled={submitting}
            className="mt-4 flex w-full items-center justify-center gap-2 rounded-lg bg-ink-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-ink-900 disabled:cursor-not-allowed disabled:bg-ink-300"
          >
            {submitting ? (
              <Spinner className="h-4 w-4 text-white" />
            ) : (
              <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            )}
            Confirm filing under the {regimeLabel(selected)}
          </button>
        </>
      )}
    </div>
  );
}
