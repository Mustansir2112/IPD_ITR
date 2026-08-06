import type { ReactNode } from "react";

type Tone = "neutral" | "info" | "payable" | "refund" | "warning";

const TONES: Record<Tone, string> = {
  neutral: "bg-ink-100 text-ink-700 border-ink-200",
  info: "bg-ink-100 text-ink-700 border-ink-300",
  payable: "bg-payable-bg text-payable-text border-payable-border",
  refund: "bg-refund-bg text-refund-text border-refund-border",
  warning: "bg-amber-50 text-amber-800 border-amber-200",
};

export function Badge({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  tone?: Tone;
}) {
  return (
    <span
      className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-medium ${TONES[tone]}`}
    >
      {children}
    </span>
  );
}
