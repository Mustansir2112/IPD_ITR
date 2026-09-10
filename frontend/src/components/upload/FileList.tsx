import { FileText, X } from "lucide-react";

import { Badge } from "../ui/Badge";

/** A hint only. The real classification is done by llama3.2:3b in n02, and
 *  the label shown here is never sent to the backend. */
function inferType(filename: string): string {
  const name = filename.toLowerCase();
  if (name.includes("26as")) return "Form 26AS";
  if (name.includes("16")) return "Form 16";
  if (name.includes("bank") || name.includes("statement")) return "Bank statement";
  if (name.includes("p&l") || name.includes("pl") || name.includes("profit"))
    return "P&L statement";
  if (name.includes("balance")) return "Balance sheet";
  if (name.includes("capital") || name.includes("gain")) return "Capital gains";
  return "Document";
}

function readableSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function FileList({
  files,
  onRemove,
}: {
  files: File[];
  onRemove: (index: number) => void;
}) {
  if (files.length === 0) return null;

  return (
    <ul className="divide-y divide-ink-100 overflow-hidden rounded-lg border border-ink-200 bg-white shadow-card">
      {files.map((file, index) => (
        <li
          key={`${file.name}-${index}`}
          className="flex items-center gap-3 px-4 py-2.5 transition-colors hover:bg-ink-50/60"
        >
          <span
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-ink-100 text-ink-600"
            aria-hidden="true"
          >
            <FileText className="h-4 w-4" />
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium text-ink-900">{file.name}</p>
            <p className="tabular text-xs text-ink-500">{readableSize(file.size)}</p>
          </div>
          <Badge>{inferType(file.name)}</Badge>
          <button
            type="button"
            onClick={() => onRemove(index)}
            aria-label={`Remove ${file.name}`}
            className="rounded-md p-1.5 text-ink-400 transition-colors hover:bg-payable-bg hover:text-payable-text"
          >
            <X className="h-4 w-4" />
          </button>
        </li>
      ))}
    </ul>
  );
}
