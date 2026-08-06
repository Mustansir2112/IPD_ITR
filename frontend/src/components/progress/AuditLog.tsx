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
      <p className="py-6 text-center text-xs text-ink-500">
        Waiting for the first documents to be read.
      </p>
    );
  }

  return (
    <div className="max-h-80 overflow-y-auto pr-1">
      <ul className="space-y-1.5">
        {entries.map((entry, index) => (
          <li
            key={`${index}-${entry.slice(0, 32)}`}
            className="flex gap-2 text-xs leading-relaxed text-ink-700"
          >
            <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-ink-300" />
            <span>{humanise(entry)}</span>
          </li>
        ))}
      </ul>
      <div ref={endRef} />
    </div>
  );
}
