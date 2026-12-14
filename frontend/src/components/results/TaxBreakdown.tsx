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
        strong ? "mt-1 border-t border-ink-200 pt-2.5 font-semibold" : ""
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
      <p className="eyebrow">Income</p>
      {(breakdown.standard_deduction ?? 0) > 0 && (
        <Row
          label="Standard deduction (Section 16)"
          value={formatDeduction(breakdown.standard_deduction)}
          muted
        />
      )}
      <Row label="Gross salary" value={formatINR(breakdown.gross_salary)} />
      {breakdown.business_income != null && (
        <Row label="Business income" value={formatINR(breakdown.business_income)} />
      )}
      <Row label="Other sources" value={formatINR(breakdown.other_income)} />
      <Row label="Ordinary income before deductions" value={formatINR(breakdown.gross_total_income)} />
      {!!breakdown.chapter_via?.donations_80g && (
        <Row label="Included in deductions · Section 80G" value={formatINR(breakdown.chapter_via.donations_80g)} muted />
      )}
      <Row
        label="Total deductions"
        value={formatDeduction(breakdown.total_deductions)}
        muted
      />
      <Row label="Income taxed at slab rates" value={formatINR(breakdown.taxable_income)} strong />

      {breakdown.total_income_including_gains != null &&
        breakdown.total_income_including_gains !== breakdown.taxable_income && (
          <Row label="Total income including gains" value={formatINR(breakdown.total_income_including_gains)} strong />
        )}

      <p className="eyebrow mt-5">Tax on that income</p>
      <div className="mt-1">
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
        {(breakdown.surcharge_before_relief ?? 0) > 0 && (
          <Row
            label={`Surcharge at ${Math.round((breakdown.surcharge_rate ?? 0) * 100)}%`}
            value={formatINR(breakdown.surcharge_before_relief)}
          />
        )}
        {(breakdown.marginal_relief ?? 0) > 0 && (
          <Row
            label="Less: marginal relief"
            value={formatDeduction(breakdown.marginal_relief)}
            muted
          />
        )}
        <Row label="Health and education cess" value={formatINR(breakdown.cess)} />
        <Row
          label="Total tax liability"
          value={formatINR(breakdown.total_tax_liability)}
          strong
        />
      </div>

      <p className="eyebrow mt-5">Tax already paid</p>
      <div className="mt-1">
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
        className={`mt-5 flex items-center justify-between rounded-xl border px-4 py-3.5 ${tone}`}
      >
        <span className="text-sm font-semibold">{positionLabel(position)}</span>
        <span className="tabular text-xl font-semibold tracking-tight">
          {formatINR(amount)}
        </span>
      </div>
    </div>
  );
}
