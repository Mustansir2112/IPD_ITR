/** Indian digit grouping throughout. en-IN gives 8,00,000 where en-US would
 *  give 800,000 -- an Indian taxpayer reads the second as wrong. */

export function formatINR(value: number | null | undefined): string {
  const amount = Number.isFinite(value as number) ? (value as number) : 0;
  return `₹${Math.abs(amount).toLocaleString("en-IN", {
    maximumFractionDigits: 0,
  })}`;
}

/** Deductions are shown in brackets on statements: (₹1,50,000). */
export function formatDeduction(value: number | null | undefined): string {
  return `(${formatINR(value)})`;
}

/** Signed amount where the sign carries meaning rather than being decoration. */
export function formatSigned(value: number | null | undefined): string {
  const amount = Number.isFinite(value as number) ? (value as number) : 0;
  return amount < 0 ? `-${formatINR(amount)}` : formatINR(amount);
}

export type Position = "payable" | "refund" | "nil";

/** net_payable_or_refund is positive when tax is owed and negative when a
 *  refund is due. Inverting this is the easiest mistake to make in the UI, so
 *  every screen derives the position from here rather than comparing inline. */
export function positionOf(netPayableOrRefund: number | null | undefined): Position {
  const amount = Number.isFinite(netPayableOrRefund as number)
    ? (netPayableOrRefund as number)
    : 0;
  if (amount > 0) return "payable";
  if (amount < 0) return "refund";
  return "nil";
}

export function positionLabel(position: Position): string {
  if (position === "payable") return "Tax payable";
  if (position === "refund") return "Refund due";
  return "Nothing payable";
}

export function regimeLabel(regime: string | null | undefined): string {
  if (regime === "old") return "Old Regime";
  if (regime === "new") return "New Regime";
  return "Not selected";
}

export function titleCase(value: string | null | undefined): string {
  if (!value) return "";
  return value.charAt(0).toUpperCase() + value.slice(1);
}

/** The backend's phase keys are internal identifiers. Showing "computation_done"
 *  to a taxpayer reads as a leaked implementation detail, so each one gets a
 *  sentence a person would actually write. */
const PHASE_LABELS: Record<string, string> = {
  initialized: "Getting started",
  ingestion_complete: "Reading your documents",
  classification_complete: "Working out what each document is",
  parsing_complete: "Pulling out the figures",
  identity_verified: "Checking your PAN",
  form_selected: "Choosing the right ITR form",
  discovery_in_progress: "Asking about your deductions",
  deductions_discovered: "Building your deduction profile",
  reconciliation_done: "Matching TDS against Form 26AS",
  computation_done: "Computing both tax regimes",
  optimization_done: "Looking for savings you have missed",
  user_decided: "Applying your regime choice",
  json_generated: "Assembling your return",
  validated: "Running final checks",
  complete: "Finished",
  error: "Something went wrong",
};

export function phaseLabel(phase: string | null | undefined): string {
  if (!phase) return "Working";
  return PHASE_LABELS[phase] ?? phase.replace(/_/g, " ");
}
