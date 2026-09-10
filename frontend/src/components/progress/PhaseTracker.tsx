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
      <h2 className="eyebrow mb-3">Steps</h2>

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
            <li key={step.label} className="relative flex gap-3 py-1.5">
              {/* The rail linking one step to the next. Drawn behind the
                  markers so a completed run reads as a single line rather
                  than thirteen unrelated ticks. */}
              {index < STEPS.length - 1 && (
                <span
                  className={`absolute left-[0.6875rem] top-6 h-[calc(100%-0.5rem)] w-px ${
                    done ? "bg-accent-200" : "bg-ink-200"
                  }`}
                  aria-hidden="true"
                />
              )}
              <span
                className={`relative z-10 mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full border transition ${
                  failed
                    ? "border-payable-border bg-payable-bg"
                    : done
                      ? "border-accent-200 bg-accent-50"
                      : isActive
                        ? "border-ink-300 bg-white shadow-card"
                        : "border-ink-200 bg-ink-50"
                }`}
                aria-hidden="true"
              >
                {failed ? (
                  <AlertCircle className="h-3.5 w-3.5 text-payable-text" />
                ) : done ? (
                  <Check className="h-3.5 w-3.5 text-accent-700" strokeWidth={3} />
                ) : isActive ? (
                  <Spinner className="h-3.5 w-3.5" />
                ) : (
                  <span className="h-1.5 w-1.5 rounded-full bg-ink-300" />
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
                          : "text-ink-400"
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
