import { FileText } from "lucide-react";
import { Link } from "react-router-dom";

export function Navbar({ pan }: { pan?: string | null }) {
  return (
    <header className="border-b border-ink-200 bg-white">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
        {/* The wordmark returns home, which is the only way out of a session
            that has gone wrong short of editing the address bar. */}
        <Link
          to="/"
          className="flex items-center gap-2.5 rounded"
          aria-label="ITR Agent, start a new filing"
        >
          <FileText className="h-5 w-5 shrink-0 text-ink-700" aria-hidden="true" />
          <span className="min-w-0">
            <span className="text-sm font-semibold text-ink-900">ITR Agent</span>
            <span className="ml-2 hidden text-xs text-ink-500 sm:inline">
              Assessment Year 2025-26
            </span>
          </span>
        </Link>

        {pan && (
          <span className="tabular shrink-0 rounded border border-ink-200 bg-ink-50 px-2 py-1 text-xs font-medium text-ink-700">
            <span className="sr-only">Permanent Account Number </span>
            PAN {pan}
          </span>
        )}
      </div>
    </header>
  );
}
