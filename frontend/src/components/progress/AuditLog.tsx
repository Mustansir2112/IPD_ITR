import { useEffect, useRef } from "react";

/** Node prefixes like "n03_parse: " are internal plumbing; the taxpayer should
 *  read what happened, not which function did it. */
function humanise(entry: string): string {
  const withoutNode = entry.replace(/^n[b]?\d{2}[a-z_]*:\s*/i, "");
  return withoutNode.charAt(0).toUpperCase() + withoutNode.slice(1);
}

export function AuditLog({ entries }: { entries: string[] }) {
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [entries.length]);

  if (entries.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center gap-2 py-10 text-center">
        <p className="text-sm text-ink-700">Reading your documents</p>
        <p className="max-w-xs text-xs leading-relaxed text-ink-500">
          This runs on your machine, so the first document can take a moment
          while the reader starts up.
        </p>
      </div>
    );
  }

  return (
    <div className="max-h-80 overflow-y-auto pr-1">
      {/* Entries append while the user watches, so the region is polite-live:
          announced when it changes, without interrupting what is being read. */}
      <ol className="space-y-1.5" aria-live="polite" aria-relevant="additions">
        {entries.map((entry, index) => (
          <li
            key={`${index}-${entry.slice(0, 32)}`}
            className="flex gap-2 text-xs leading-relaxed text-ink-700"
          >
            <span
              className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-ink-300"
              aria-hidden="true"
            />
            {/* break-words stops a long employer name or a crore-scale figure
                from pushing the panel sideways. */}
            <span className="min-w-0 break-words">{humanise(entry)}</span>
          </li>
        ))}
      </ol>
      <div ref={endRef} />
    </div>
  );
}
