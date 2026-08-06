import { formatDeduction, formatINR, positionLabel, positionOf } from "../../lib/format";
import type { TaxBreakdown as Breakdown } from "../../types";

function Row({
  label,
  value,
  muted = false,
  strong = false,
}: {
  label: string;
  value: string;
  muted?: boolean;
  strong?: boolean;
}) {
  return (
    <div
      className={`flex items-baseline justify-between py-1.5 ${
        strong ? "border-t border-ink-200 pt-2.5 font-semibold" : ""
      }`}
    >
      <span className={`text-sm ${muted ? "text-ink-500" : "text-ink-700"}`}>
        {label}
      </span>
      <span
        className={`tabular text-sm ${
          strong ? "text-ink-900" : muted ? "text-ink-500" : "text-ink-900"
        }`}
      >
        {value}
      </span>
    </div>
  );
}

export function TaxBreakdown({ breakdown }: { breakdown: Breakdown }) {
  const position = positionOf(breakdown.net_payable_or_refund);
  const amount = Math.abs(breakdown.net_payable_or_refund);

  const tone =
    position === "payable"
      ? "border-payable-border bg-payable-bg text-payable-text"
      : position === "refund"
        ? "border-refund-border bg-refund-bg text-refund-text"
        : "border-ink-200 bg-ink-50 text-ink-700";

  return (
    <div>
      <Row label="Gross total income" value={formatINR(breakdown.gross_total_income)} />
      <Row
        label="Total deductions"
        value={formatDeduction(breakdown.total_deductions)}
        muted
      />
      <Row label="Taxable income" value={formatINR(breakdown.taxable_income)} strong />

      <div className="mt-3">
        <Row label="Tax on income" value={formatINR(breakdown.tax_on_income)} />
        {breakdown.rebate_87a > 0 && (
          <Row
            label="Rebate under Section 87A"
            value={formatDeduction(breakdown.rebate_87a)}
            muted
          />
        )}
        {(breakdown.capital_gains_tax ?? 0) > 0 && (
          <Row
            label="Capital gains tax"
            value={formatINR(breakdown.capital_gains_tax)}
          />
        )}
        <Row label="Health and education cess" value={formatINR(breakdown.cess)} />
        <Row
          label="Total tax liability"
          value={formatINR(breakdown.total_tax_liability)}
          strong
        />
      </div>

      <div className="mt-3">
        <Row
          label="TDS already deducted"
          value={formatDeduction(breakdown.tds_already_paid)}
          muted
        />
        {breakdown.advance_tax_paid > 0 && (
          <Row
            label="Advance and self-assessment tax"
            value={formatDeduction(breakdown.advance_tax_paid)}
            muted
          />
        )}
      </div>

      <div
        className={`mt-4 flex items-center justify-between rounded-lg border px-4 py-3 ${tone}`}
      >
        <span className="text-sm font-semibold">{positionLabel(position)}</span>
        <span className="tabular text-lg font-semibold">{formatINR(amount)}</span>
      </div>
    </div>
  );
}
