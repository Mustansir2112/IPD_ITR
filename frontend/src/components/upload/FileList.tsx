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
    <ul className="divide-y divide-ink-100 rounded-lg border border-ink-200 bg-white">
      {files.map((file, index) => (
        <li
          key={`${file.name}-${index}`}
          className="flex items-center gap-3 px-4 py-2.5"
        >
          <FileText className="h-4 w-4 shrink-0 text-ink-500" aria-hidden="true" />
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium text-ink-900">{file.name}</p>
            <p className="tabular text-xs text-ink-500">{readableSize(file.size)}</p>
          </div>
          <Badge>{inferType(file.name)}</Badge>
          <button
            type="button"
            onClick={() => onRemove(index)}
            aria-label={`Remove ${file.name}`}
            className="rounded p-1 text-ink-500 hover:bg-ink-100 hover:text-ink-900"
          >
            <X className="h-4 w-4" />
          </button>
        </li>
      ))}
    </ul>
  );
}
