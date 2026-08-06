import { Scale } from "lucide-react";

import { formatINR } from "../../lib/format";
import type { PresumptiveInterrupt } from "../../types";
import { Spinner } from "../ui/Spinner";

/** The business-track interrupt. The architecture document lists only three
 *  interrupt types and omits this one, but nb03 raises it whenever a taxpayer
 *  qualifies for presumptive taxation under Section 44AD or 44ADA. */
export function PresumptiveOptIn({
  interrupt,
  onDecide,
  submitting,
}: {
  interrupt: PresumptiveInterrupt;
  onDecide: (optIn: boolean) => void;
  submitting: boolean;
}) {
  const { scheme, gross_receipts, presumptive_income, actual_net_profit } = interrupt;
  const presumptiveIsLower =
    actual_net_profit !== null && presumptive_income < actual_net_profit;

  return (
    <div>
      <div className="mb-4 flex gap-3 rounded-lg border border-ink-200 bg-ink-50 px-4 py-3">
        <Scale className="mt-0.5 h-4 w-4 shrink-0 text-ink-700" aria-hidden="true" />
        <div>
          <p className="text-sm font-semibold text-ink-900">
            You qualify for presumptive taxation under Section {scheme}
          </p>
          <p className="mt-1 text-xs leading-relaxed text-ink-700">
            On turnover of {formatINR(gross_receipts)} you may declare a fixed
            percentage as income instead of maintaining audited books of account.
          </p>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <div className="rounded-lg border border-ink-200 bg-white p-4">
          <p className="text-xs font-medium text-ink-500">
            Taxed on, under Section {scheme}
          </p>
          <p className="tabular mt-1 text-lg font-semibold text-ink-900">
            {formatINR(presumptive_income)}
          </p>
          <p className="mt-2 text-xs text-ink-500">
            No books of account, no tax audit. Business expenses and
            depreciation are treated as already allowed.
          </p>
        </div>

        <div className="rounded-lg border border-ink-200 bg-white p-4">
          <p className="text-xs font-medium text-ink-500">
            Taxed on, declaring actual profit
          </p>
          <p className="tabular mt-1 text-lg font-semibold text-ink-900">
            {actual_net_profit !== null ? formatINR(actual_net_profit) : "Not determined"}
          </p>
          <p className="mt-2 text-xs text-ink-500">
            Requires books of account, and a tax audit above the prescribed
            turnover.
          </p>
        </div>
      </div>

      {actual_net_profit !== null && (
        <p className="mt-3 rounded border border-ink-200 bg-white px-3 py-2 text-xs text-ink-700">
          {presumptiveIsLower
            ? `Opting in would have you taxed on ${formatINR(
                actual_net_profit - presumptive_income,
              )} less income.`
            : `Declaring actual profit would have you taxed on ${formatINR(
                presumptive_income - actual_net_profit,
              )} less income, though it requires books of account.`}
        </p>
      )}

      <div className="mt-5 flex gap-3">
        <button
          type="button"
          onClick={() => onDecide(true)}
          disabled={submitting}
          className="flex flex-1 items-center justify-center gap-2 rounded-lg bg-ink-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-ink-900 disabled:cursor-not-allowed disabled:bg-ink-300"
        >
          {submitting && <Spinner className="h-4 w-4 text-white" />}
          Opt in to Section {scheme}
        </button>
        <button
          type="button"
          onClick={() => onDecide(false)}
          disabled={submitting}
          className="flex-1 rounded-lg border border-ink-200 px-4 py-2.5 text-sm font-semibold text-ink-700 hover:bg-ink-50 disabled:cursor-not-allowed disabled:opacity-60"
        >
          Declare actual profit
        </button>
      </div>
    </div>
  );
}
