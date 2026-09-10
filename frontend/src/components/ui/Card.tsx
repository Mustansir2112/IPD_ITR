import type { ReactNode } from "react";

interface CardProps {
  title?: string;
  subtitle?: string;
  /** A small icon shown beside the title. Purely decorative. */
  icon?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  /** Raises the card off the page. Reserve it for the one panel on a screen
   *  that carries the answer the taxpayer came for. */
  emphasis?: boolean;
  /** Drops the inner padding, for a card whose child is a full-bleed table. */
  flush?: boolean;
}

export function Card({
  title,
  subtitle,
  icon,
  actions,
  children,
  className = "",
  emphasis = false,
  flush = false,
}: CardProps) {
  return (
    <section
      className={`${emphasis ? "surface-raised" : "surface"} overflow-hidden ${className}`}
    >
      {(title || actions) && (
        <header className="flex items-start justify-between gap-4 border-b border-ink-100 bg-ink-50/60 px-5 py-3.5">
          <div className="flex min-w-0 items-start gap-2.5">
            {icon && (
              <span className="mt-0.5 shrink-0 text-ink-400" aria-hidden="true">
                {icon}
              </span>
            )}
            <div className="min-w-0">
              {title && (
                <h2 className="text-sm font-semibold tracking-tight text-ink-900">
                  {title}
                </h2>
              )}
              {subtitle && (
                <p className="mt-0.5 text-xs leading-relaxed text-ink-500">{subtitle}</p>
              )}
            </div>
          </div>
          {actions && <div className="shrink-0">{actions}</div>}
        </header>
      )}
      <div className={flush ? "" : "px-5 py-4"}>{children}</div>
    </section>
  );
}
