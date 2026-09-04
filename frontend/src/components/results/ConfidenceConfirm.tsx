import { AlertTriangle } from "lucide-react";
import { useState } from "react";

import type { ConfidenceInterrupt } from "../../types";
import { Spinner } from "../ui/Spinner";

/** Field keys arrive as "form16b.gross_salary". Show the taxpayer the field,
 *  not the internal document key. */
function readableField(key: string): string {
  const [, field = key] = key.split(".");
  return field
    .replace(/_/g, " ")
    .replace(/\b\w/g, (character) => character.toUpperCase());
}

function sourceOf(key: string): string {
  const [source] = key.split(".");
  const names: Record<string, string> = {
    form16a: "Form 16 Part A",
    form16b: "Form 16 Part B",
    form26as: "Form 26AS",
    bank_statement: "Bank statement",
    itr3_pl: "P&L statement",
    capital_gains: "Capital gains statement",
  };
  return names[source] ?? source;
}

export function ConfidenceConfirm({
  interrupt,
  onConfirm,
  submitting,
}: {
  interrupt: ConfidenceInterrupt;
  onConfirm: (corrections: Record<string, number>) => void;
  submitting: boolean;
}) {
  const [values, setValues] = useState<Record<string, string>>({});

  function submit(event: React.FormEvent) {
    event.preventDefault();
    // Only send fields the user actually corrected. An untouched field means
    // "the extracted value was right", which the backend treats as confirmed.
    const corrections: Record<string, number> = {};
    for (const [key, raw] of Object.entries(values)) {
      const parsed = Number(raw.replace(/[^0-9.-]/g, ""));
      if (raw.trim() !== "" && Number.isFinite(parsed)) corrections[key] = parsed;
    }
    onConfirm(corrections);
  }

  return (
    <form onSubmit={submit}>
      <div className="mb-4 flex gap-3 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
        <div>
          <p className="text-sm font-semibold text-amber-900">
            Please check these values before we finalise
          </p>
          <p className="mt-1 text-xs leading-relaxed text-amber-800">
            {interrupt.message} Leave a box empty if the value we read was
            correct.
          </p>
        </div>
      </div>

      <ul className="space-y-3">
        {interrupt.fields.map((field) => (
          <li key={field} className="flex items-center gap-3">
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium text-ink-900">
                {readableField(field)}
              </p>
              <p className="text-xs text-ink-500">{sourceOf(field)}</p>
            </div>
            <input
              inputMode="numeric"
              aria-label={`Corrected amount for ${readableField(field)} from ${sourceOf(field)}`}
              placeholder="Correct amount"
              value={values[field] ?? ""}
              onChange={(e) =>
                setValues((current) => ({ ...current, [field]: e.target.value }))
              }
              className="tabular w-40 rounded-lg border border-ink-200 px-3 py-1.5 text-sm outline-none placeholder:text-ink-300 focus:border-ink-500"
            />
          </li>
        ))}
      </ul>

      <button
        type="submit"
        disabled={submitting}
        className="mt-5 flex w-full items-center justify-center gap-2 rounded-lg bg-ink-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-ink-900 disabled:cursor-not-allowed disabled:bg-ink-300"
      >
        {submitting && <Spinner className="h-4 w-4 text-white" />}
        Confirm and continue
      </button>
    </form>
  );
}
