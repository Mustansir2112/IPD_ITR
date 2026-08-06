import { AlertCircle, AlertTriangle, CheckCircle2, Info } from "lucide-react";

import type { ValidationFlag } from "../../types";

const ORDER: Record<string, number> = { error: 0, warning: 1, info: 2 };

export function ValidationFlags({ flags }: { flags: ValidationFlag[] }) {
  if (flags.length === 0) {
    return (
      <div className="flex items-center gap-2 text-sm text-refund-text">
        <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
        All validation checks passed with no issues.
      </div>
    );
  }

  // Errors block filing, warnings do not. Sorting keeps the blocking items at
  // the top where they cannot be missed.
  const sorted = [...flags].sort(
    (a, b) => (ORDER[a.severity] ?? 3) - (ORDER[b.severity] ?? 3),
  );

  return (
    <ul className="space-y-2">
      {sorted.map((flag, index) => {
        const isError = flag.severity === "error";
        const isWarning = flag.severity === "warning";
        const Icon = isError ? AlertCircle : isWarning ? AlertTriangle : Info;

        return (
          <li
            key={`${flag.field}-${index}`}
            className={`flex gap-2.5 rounded-lg border px-3 py-2.5 ${
              isError
                ? "border-payable-border bg-payable-bg"
                : isWarning
                  ? "border-amber-200 bg-amber-50"
                  : "border-ink-200 bg-white"
            }`}
          >
            <Icon
              className={`mt-0.5 h-4 w-4 shrink-0 ${
                isError
                  ? "text-payable-text"
                  : isWarning
                    ? "text-amber-700"
                    : "text-ink-500"
              }`}
              aria-hidden="true"
            />
            <div className="min-w-0">
              <p
                className={`text-sm leading-relaxed ${
                  isError
                    ? "text-payable-text"
                    : isWarning
                      ? "text-amber-900"
                      : "text-ink-700"
                }`}
              >
                {flag.issue}
              </p>
              <p className="mt-0.5 text-xs text-ink-500">{flag.field}</p>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
