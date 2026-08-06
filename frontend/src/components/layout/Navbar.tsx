import { FileText } from "lucide-react";

export function Navbar({ pan }: { pan?: string | null }) {
  return (
    <header className="border-b border-ink-200 bg-white">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-3">
        <div className="flex items-center gap-2.5">
          <FileText className="h-5 w-5 text-ink-700" aria-hidden="true" />
          <div>
            <span className="text-sm font-semibold text-ink-900">ITR Agent</span>
            <span className="ml-2 text-xs text-ink-500">
              Assessment Year 2025-26
            </span>
          </div>
        </div>
        {pan && (
          <span className="tabular rounded border border-ink-200 bg-ink-50 px-2 py-1 text-xs font-medium text-ink-700">
            PAN {pan}
          </span>
        )}
      </div>
    </header>
  );
}
