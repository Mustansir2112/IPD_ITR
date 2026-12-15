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
  const sections = breakdown.sections;
  const rebate = breakdown.rebate ?? breakdown.rebate_87a;
  const chapter = breakdown.chapter_via;
  const gains = breakdown.capital_gains_breakdown;
  const details: [string, number | undefined][] = [
    ["Investments including employee NPS", chapter?.investments],
    ["Employee pension included above", chapter?.employee_nps],
    ["Additional voluntary NPS", chapter?.nps_additional],
    ["Employer NPS", breakdown.employer_nps],
    ["Health insurance", chapter?.health_insurance_self],
    ["Parents’ insurance", chapter?.health_insurance_parents],
    ["Housing interest", chapter?.home_loan_interest],
    ["Education interest", chapter?.education_loan_interest],
    ["Deposit interest deduction", chapter?.interest_deduction],
  ];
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
      <Row label="Gross salary" value={formatINR(breakdown.gross_salary)} />
      {!!breakdown.lta_exemption && <Row label="LTA exemption" value={formatDeduction(breakdown.lta_exemption)} />}
      {!!breakdown.hra_exemption && (
        <Row label="HRA exemption" value={formatDeduction(breakdown.hra_exemption)} muted />
      )}
      {(breakdown.standard_deduction ?? 0) > 0 && (
        <Row
          label={sections?.standard_deduction && !breakdown.assessment_year
            ? `Standard deduction (Section ${sections.standard_deduction})` : "Standard deduction (Section 16)"}
          value={formatDeduction(breakdown.standard_deduction)}
          muted
        />
      )}
      {!!breakdown.professional_tax && (
        <Row label="Professional tax" value={formatDeduction(breakdown.professional_tax)} muted />
      )}
      {!!breakdown.gross_salary && breakdown.salary_income != null && (
        <Row label="Income from salary" value={formatINR(breakdown.salary_income)} />
      )}
      {breakdown.business_income != null && (
        <Row label="Business income" value={formatINR(breakdown.business_income)} />
      )}
      <Row label="Other sources" value={formatINR(breakdown.other_income)} />
      <Row label="Ordinary income" value={formatINR(breakdown.gross_total_income)} />
      {!!breakdown.slab_gains && <Row label="Gains included at slab rates" value={formatINR(breakdown.slab_gains)} />}
      {!!breakdown.special_rate_income && <Row label="Special-rate income" value={formatINR(breakdown.special_rate_income)} />}
      {breakdown.total_gross_income != null && <Row label="Gross total income" value={formatINR(breakdown.total_gross_income)} />}
      {details.map(([label, value]) => value ? <Row key={label} label={label} value={formatINR(value)} muted /> : null)}
      {!!breakdown.chapter_via?.donations_80g && (
        <Row label={`Donations · Section ${sections?.donations ?? "80G"}`} value={formatINR(breakdown.chapter_via.donations_80g)} muted />
      )}
      <Row
        label="Further deductions"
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
        <Row label="Tax at slab rates" value={formatINR(breakdown.tax_on_income)} />
        {!!breakdown.slab_breakdown?.length && (
          <details className="my-2 rounded-lg bg-ink-50 px-3 py-2">
            <summary className="cursor-pointer text-xs font-semibold text-accent-700">
              Show slab calculation for {breakdown.assessment_year ? `AY ${breakdown.assessment_year.replace("-", "–")}` : breakdown.period_label ?? "AY 2025–26"}
            </summary>
            {breakdown.slab_breakdown.map((band, index) => (
              <Row key={index}
                label={`${formatINR(band.amount)} at ${Math.round(band.rate * 100)}%`}
                value={formatINR(band.tax)}
              />
            ))}
          </details>
        )}
        {rebate > 0 && (
          <Row
            label={`Rebate under Section ${sections?.rebate ?? "87A"}`}
            value={formatDeduction(rebate)}
            muted
          />
        )}
        {!!breakdown.rebate_relief && <Row label="Rebate marginal relief" value={formatDeduction(breakdown.rebate_relief)} />}
        {(breakdown.capital_gains_tax ?? 0) > 0 && (
          <Row
            label="Capital gains tax"
            value={formatINR(breakdown.capital_gains_tax)}
          />
        )}
        {gains && !!gains.total_gains && (
          <details className="my-2 rounded-lg bg-ink-50 px-3 py-2">
            <summary className="cursor-pointer text-xs font-semibold text-accent-700">Special-rate tax before rebate</summary>
            <Row label="Short-term equity tax" value={formatINR(gains.equity_stcg_tax)} />
            <Row label="Long-term equity tax" value={formatINR(gains.equity_ltcg_tax)} />
            <Row label="Long-term property tax" value={formatINR(gains.property_ltcg_tax)} />
            <Row label="Long-term debt tax" value={formatINR(gains.debt_ltcg_tax)} />
            <Row label="Unused basic exemption applied" value={formatINR(gains.basic_exemption_used)} />
          </details>
        )}
        {(breakdown.surcharge_before_relief ?? 0) > 0 && (
          <Row
            label={`Surcharge at ${Math.round((breakdown.surcharge_rate ?? 0) * 100)}%`}
            value={formatINR(breakdown.surcharge_before_relief)}
          />
        )}
        {(breakdown.marginal_relief ?? 0) > 0 && (
          <Row
            label="Surcharge marginal relief"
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
        {!!breakdown.tcs && <Row label="TCS" value={formatDeduction(breakdown.tcs)} />}
        {!!breakdown.self_assessment_tax && <Row label="Self-assessment tax" value={formatDeduction(breakdown.self_assessment_tax)} />}
        {!!breakdown.advance_only && <Row label="Advance tax" value={formatDeduction(breakdown.advance_only)} />}
        {breakdown.advance_only == null && breakdown.advance_tax_paid > 0 && (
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
