import { AlertCircle, Check } from "lucide-react";

import { Spinner } from "../ui/Spinner";

/** Mirrors PHASE_TO_PERCENT in api/schemas.py. The percentage decides which
 *  steps are already behind us, so the two must stay in step. */
const STEPS: { label: string; at: number }[] = [
  { label: "Reading documents", at: 10 },
  { label: "Identifying document types", at: 20 },
  { label: "Extracting figures", at: 30 },
  { label: "Verifying PAN", at: 35 },
  { label: "Selecting ITR form", at: 40 },
  { label: "Finding deductions", at: 60 },
  { label: "Reconciling TDS", at: 65 },
  { label: "Computing both regimes", at: 75 },
  { label: "Looking for savings", at: 80 },
  { label: "Awaiting your decision", at: 85 },
  { label: "Building the return", at: 90 },
  { label: "Validating", at: 95 },
  { label: "Generating documents", at: 100 },
];

export function PhaseTracker({
  percent,
  hasError,
}: {
  percent: number;
  hasError: boolean;
}) {
  const activeIndex = STEPS.findIndex((step) => percent < step.at);

  return (
    <ol className="space-y-0.5">
      {STEPS.map((step, index) => {
        const done = percent >= step.at;
        const active = index === activeIndex;
        const failed = active && hasError;

        return (
          <li key={step.label} className="flex items-center gap-2.5 py-1">
            <span className="flex h-4 w-4 shrink-0 items-center justify-center">
              {failed ? (
                <AlertCircle className="h-4 w-4 text-payable-text" />
              ) : done ? (
                <Check className="h-4 w-4 text-refund-text" />
              ) : active ? (
                <Spinner className="h-3.5 w-3.5" />
              ) : (
                <span className="h-1.5 w-1.5 rounded-full bg-ink-200" />
              )}
            </span>
            <span
              className={
                failed
                  ? "text-xs font-medium text-payable-text"
                  : done
                    ? "text-xs text-ink-500"
                    : active
                      ? "text-xs font-semibold text-ink-900"
                      : "text-xs text-ink-300"
              }
            >
              {step.label}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
