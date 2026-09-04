import { AlertCircle, Check } from "lucide-react";

import { Spinner } from "../ui/Spinner";

/** Mirrors PHASE_TO_PERCENT in api/schemas.py. Keyed on percent rather than the
 *  phase string because a node can report the same phase twice (the discovery
 *  loop) and because percent never travels backwards in the store. */
const STEPS: { label: string; detail: string; at: number }[] = [
  { label: "Reading documents", detail: "Pulling text out of your PDFs", at: 10 },
  { label: "Identifying documents", detail: "Form 16, 26AS, P&L or bank statement", at: 20 },
  { label: "Extracting figures", detail: "Salary, deductions and tax deducted", at: 30 },
  { label: "Verifying PAN", detail: "Checking identity across documents", at: 35 },
  { label: "Selecting ITR form", detail: "ITR-1, 2, 3 or 4", at: 40 },
  { label: "Finding deductions", detail: "Asking what your documents cannot tell us", at: 60 },
  { label: "Reconciling TDS", detail: "Form 16 against Form 26AS", at: 65 },
  { label: "Computing tax", detail: "Old and new regime, side by side", at: 75 },
  { label: "Looking for savings", detail: "Unused deduction capacity", at: 80 },
  { label: "Your decision", detail: "Confirming which regime to file under", at: 85 },
  { label: "Building the return", detail: "Assembling the ITR JSON", at: 90 },
  { label: "Validating", detail: "Cross-checking every figure", at: 95 },
  { label: "Generating documents", detail: "Your JSON and summary PDF", at: 100 },
];

export function PhaseTracker({
  percent,
  hasError,
}: {
  percent: number;
  hasError: boolean;
}) {
  const activeIndex = STEPS.findIndex((step) => percent < step.at);
  const active = activeIndex === -1 ? null : STEPS[activeIndex];

  return (
    <div>
      <h2 className="mb-3 text-xs font-semibold uppercase tracking-wider text-ink-500">
        Progress
      </h2>

      {/* Screen readers get the current step announced without the whole list
          being re-read every time a node completes. */}
      <p className="sr-only" aria-live="polite" aria-atomic="true">
        {active
          ? `Step ${activeIndex + 1} of ${STEPS.length}: ${active.label}. ${active.detail}.`
          : "All steps complete."}
      </p>

      <ol className="space-y-0.5">
        {STEPS.map((step, index) => {
          const done = percent >= step.at;
          const isActive = index === activeIndex;
          const failed = isActive && hasError;

          return (
            <li key={step.label} className="flex gap-2.5 py-1">
              <span
                className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center"
                aria-hidden="true"
              >
                {failed ? (
                  <AlertCircle className="h-4 w-4 text-payable-text" />
                ) : done ? (
                  <Check className="h-4 w-4 text-refund-text" />
                ) : isActive ? (
                  <Spinner className="h-3.5 w-3.5" />
                ) : (
                  <span className="h-1.5 w-1.5 rounded-full bg-ink-200" />
                )}
              </span>

              <span className="min-w-0">
                <span
                  className={`block text-xs leading-snug ${
                    failed
                      ? "font-semibold text-payable-text"
                      : done
                        ? "text-ink-500"
                        : isActive
                          ? "font-semibold text-ink-900"
                          : "text-ink-300"
                  }`}
                >
                  {step.label}
                </span>
                {isActive && (
                  <span className="mt-0.5 block text-[0.68rem] leading-snug text-ink-500">
                    {step.detail}
                  </span>
                )}
              </span>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
