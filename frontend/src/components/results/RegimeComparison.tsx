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
  // The liability is the number the taxpayer is actually choosing between, so
  // it is pulled out of the list and shown at display size. The supporting
  // figures explain how it was reached and stay secondary.
  const rows: [string, number | undefined][] = [];
  if (summary.gross_salary) {
    rows.push(
      ["Gross salary", summary.gross_salary],
      ["HRA exemption", summary.hra_exemption],
      ["LTA exemption", summary.lta_exemption],
      ["Standard deduction", summary.standard_deduction],
      ["Professional tax deducted", summary.professional_tax],
      ["Income from salary", summary.salary_income],
    );
  }
  rows.push(
    ["Gross total income", summary.total_gross_income],
    ["Further deductions", summary.total_deductions],
    ["Taxable income", summary.total_income_including_gains ?? summary.taxable_income],
    ["Slab tax", summary.tax_on_income],
    ["Special-rate tax", summary.capital_gains_tax],
    ["Rebate", summary.rebate ?? summary.rebate_87a],
    ["Rebate relief", summary.rebate_relief],
    ["Net surcharge", summary.surcharge],
    ["Cess", summary.cess],
    ["Credits", summary.total_paid],
    [(summary.net_payable_or_refund ?? 0) < 0 ? "Refund" : "Balance due", Math.abs(summary.net_payable_or_refund ?? 0)],
  );

  return (
    <div
      className={`relative flex flex-col rounded-xl border p-5 transition ${
        selected
          ? "border-accent-500 bg-white shadow-lift ring-1 ring-accent-500"
          : "border-ink-200 bg-white shadow-card hover:border-ink-300"
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-semibold tracking-tight text-ink-900">
          {regimeLabel(regime)}
        </h3>
        {recommended && (
          <Badge tone="accent" icon={<Sparkles className="h-3 w-3" />}>
            Recommended
          </Badge>
        )}
      </div>

      <p className="eyebrow mt-4">Tax liability</p>
      <p className="tabular mt-0.5 text-[1.75rem] font-semibold leading-none tracking-tight text-ink-900">
        {formatINR(summary.total_tax_liability)}
      </p>

      <dl className="mt-4 space-y-1.5 border-t border-ink-100 pt-3.5">
        {rows.filter(([,value]) => value != null).map(([label, value]) => (
          <div key={label} className="flex items-baseline justify-between gap-3">
            <dt className="text-xs text-ink-500">{label}</dt>
            <dd className="tabular text-sm font-medium text-ink-800">
              {formatINR(value)}
            </dd>
          </div>
        ))}
      </dl>

      {!readOnly && (
        <button
          type="button"
          onClick={onSelect}
          aria-pressed={selected}
          className={`mt-5 w-full rounded-lg border px-3 py-2 text-xs font-semibold transition ${
            selected
              ? "border-accent-600 bg-accent-600 text-white"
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
  const [selected, setSelected] = useState<Regime | null>(chosenRegime ?? null);
  const active = readOnly ? (chosenRegime ?? recommendedRegime) : selected;

  return (
    <div>
      <div className="mb-5 flex gap-3.5 rounded-xl border border-accent-200 bg-accent-50 px-4 py-3.5">
        <span
          className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent-100 text-accent-700"
          aria-hidden="true"
        >
          <Sparkles className="h-4 w-4" />
        </span>
        <div>
          <p className="text-sm font-semibold text-accent-700">
            We recommend the {regimeLabel(recommendedRegime)}
            {estimatedSaving && estimatedSaving > 0
              ? ` — you save ${formatINR(estimatedSaving)}`
              : ""}
          </p>
          <p className="mt-1 text-xs leading-relaxed text-accent-700/90">
            {recommendationReason}
          </p>
        </div>
      </div>

      {readOnly && (
        <figure className="mb-5 rounded-lg bg-ink-50 p-4">
          <figcaption className="mb-3 text-sm font-medium text-ink-900">Liability before tax credits</figcaption>
          {([["Old", oldSummary], ["New", newSummary]] as const).map(([label, summary]) => (
            <div key={label} className="mt-2 grid grid-cols-[2rem_1fr_6rem] items-center gap-3 text-xs">
              <span>{label}</span>
              <meter className="w-full accent-accent-700" aria-label={label + " regime liability"}
                min={0} max={Math.max(oldSummary.total_tax_liability ?? 0, newSummary.total_tax_liability ?? 0, 1)}
                value={summary.total_tax_liability ?? 0} />
              <span className="tabular text-right">{formatINR(summary.total_tax_liability)}</span>
            </div>
          ))}
        </figure>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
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
          {selected && selected !== recommendedRegime && (estimatedSaving ?? 0) > 0 && (
            <p className="mt-4 rounded-lg border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs leading-relaxed text-amber-800">
              You are overriding the recommendation. Filing under the{" "}
              {regimeLabel(selected)} will cost you more tax than the{" "}
              {regimeLabel(recommendedRegime)}.
            </p>
          )}
          <button
            type="button"
            onClick={() => selected && onConfirm(selected)}
            disabled={submitting || !selected}
            className="btn-primary mt-5 w-full py-3"
          >
            {submitting ? (
              <Spinner className="h-4 w-4 text-white" />
            ) : (
              <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            )}
            {selected ? `Confirm ${regimeLabel(selected)}` : "Choose a regime"}
          </button>
        </>
      )}
    </div>
  );
}
