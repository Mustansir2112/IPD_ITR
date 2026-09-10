import type { ReactNode } from "react";

type Tone = "neutral" | "info" | "accent" | "payable" | "refund" | "warning";

const TONES: Record<Tone, string> = {
  neutral: "bg-ink-100 text-ink-600 border-ink-200",
  info: "bg-ink-100 text-ink-700 border-ink-300",
  accent: "bg-accent-50 text-accent-700 border-accent-200",
  payable: "bg-payable-bg text-payable-text border-payable-border",
  refund: "bg-refund-bg text-refund-text border-refund-border",
  warning: "bg-amber-50 text-amber-800 border-amber-200",
};

export function Badge({
  children,
  tone = "neutral",
  icon,
}: {
  children: ReactNode;
  tone?: Tone;
  icon?: ReactNode;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium ${TONES[tone]}`}
    >
      {icon && (
        <span className="shrink-0" aria-hidden="true">
          {icon}
        </span>
      )}
      {children}
    </span>
  );
}
