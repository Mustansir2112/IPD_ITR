import { ShieldCheck } from "lucide-react";
import { teamMode } from "../../api/client";
import { Link } from "react-router-dom";

export function Navbar({ pan }: { pan?: string | null }) {
  return (
    // Sticky so the way out of a session stays reachable on a long results
    // page, translucent so content scrolling under it still reads as one page.
    <header className="sticky top-0 z-30 border-b border-ink-200/80 bg-white/85 backdrop-blur-md">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
        {/* The wordmark returns home, which is the only way out of a session
            that has gone wrong short of editing the address bar. */}
        <Link
          to="/"
          className="group flex items-center gap-2.5 rounded"
          aria-label="ITR Agent, start a new filing"
        >
          <span
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-ink-gradient shadow-card transition group-hover:shadow-lift"
            aria-hidden="true"
          >
            <ShieldCheck className="h-4 w-4 text-white" strokeWidth={2.2} />
          </span>
          <span className="flex min-w-0 flex-col leading-none">
            <span className="text-sm font-semibold tracking-tight text-ink-900">
              ITR Agent
            </span>
            <span className="mt-0.5 hidden text-[0.6875rem] font-medium text-ink-500 sm:inline">
              Assessment Year 2025&#8209;26
            </span>
          </span>
        </Link>

        {teamMode && (
          <form method="post" action="/team/logout">
            <button className="text-sm font-semibold text-accent-700">Sign out</button>
          </form>
        )}
        {pan && (
          <span className="tabular shrink-0 rounded-md border border-ink-200 bg-ink-50 px-2.5 py-1 text-xs font-semibold text-ink-700">
            <span className="sr-only">Permanent Account Number </span>
            PAN ending {pan.slice(-4)}
          </span>
        )}
      </div>
    </header>
  );
}
