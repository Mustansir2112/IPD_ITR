import { TrendingUp } from "lucide-react";

import { formatINR } from "../../lib/format";
import type { OptimizationSuggestion } from "../../types";
import { Badge } from "../ui/Badge";

export function OptimizationPanel({
  suggestions,
  accepted,
}: {
  suggestions: OptimizationSuggestion[];
  accepted: string[];
}) {
  if (suggestions.length === 0) {
    return (
      <p className="text-sm text-ink-500">
        No unused deduction capacity was found. You have claimed everything
        available to you this year.
      </p>
    );
  }

  const totalSaving = suggestions.reduce(
    (sum, suggestion) => sum + (suggestion.additional_tax_saved ?? 0),
    0,
  );

  return (
    <div>
      {totalSaving > 0 && (
        <p className="mb-4 flex items-center gap-2 text-sm text-ink-700">
          <TrendingUp className="h-4 w-4 text-refund-text" aria-hidden="true" />
          Investing the gaps below could save up to{" "}
          <span className="font-semibold text-ink-900">{formatINR(totalSaving)}</span>{" "}
          next year.
        </p>
      )}

      <ul className="space-y-3">
        {suggestions.map((suggestion) => (
          <li
            key={suggestion.section}
            className="rounded-lg border border-ink-200 bg-white p-4"
          >
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-2">
                <Badge tone="info">{suggestion.section}</Badge>
                {accepted.includes(suggestion.section) && (
                  <Badge tone="refund">Accepted</Badge>
                )}
              </div>
              {suggestion.additional_tax_saved != null &&
                suggestion.additional_tax_saved > 0 && (
                  <span className="tabular shrink-0 text-sm font-semibold text-refund-text">
                    saves {formatINR(suggestion.additional_tax_saved)}
                  </span>
                )}
            </div>

            {suggestion.description && (
              <p className="mt-2 text-sm leading-relaxed text-ink-700">
                {suggestion.description}
              </p>
            )}

            {suggestion.gap != null && suggestion.gap > 0 && (
              <p className="tabular mt-2 text-xs text-ink-500">
                Unused this year: {formatINR(suggestion.gap)}
              </p>
            )}

            {suggestion.suggested_instruments &&
              suggestion.suggested_instruments.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {suggestion.suggested_instruments.map((instrument) => (
                    <span
                      key={instrument}
                      className="rounded bg-ink-100 px-2 py-0.5 text-xs text-ink-700"
                    >
                      {instrument}
                    </span>
                  ))}
                </div>
              )}
          </li>
        ))}
      </ul>
    </div>
  );
}
