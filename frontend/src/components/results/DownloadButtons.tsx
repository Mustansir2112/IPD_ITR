import { Download, FileJson, FileText } from "lucide-react";
import { useState } from "react";
import toast from "react-hot-toast";

import { downloadArtifact } from "../../api/client";
import { Spinner } from "../ui/Spinner";

export function DownloadButtons({ sessionId }: { sessionId: string }) {
  const [busy, setBusy] = useState<"json" | "pdf" | null>(null);

  async function handle(artifact: "json" | "pdf") {
    setBusy(artifact);
    try {
      await downloadArtifact(sessionId, artifact);
    } catch {
      toast.error(`Could not download the ${artifact.toUpperCase()} file.`);
    } finally {
      setBusy(null);
    }
  }

  const buttons = [
    {
      artifact: "json" as const,
      Icon: FileJson,
      label: "ITR JSON",
      hint: "Upload to the income tax portal",
    },
    {
      artifact: "pdf" as const,
      Icon: FileText,
      label: "Summary PDF",
      hint: "Full working and decision log",
    },
  ];

  return (
    <div className="grid gap-3">
      {buttons.map(({ artifact, Icon, label, hint }) => (
        <button
          key={artifact}
          type="button"
          onClick={() => handle(artifact)}
          disabled={busy !== null}
          className="group flex items-center gap-3 rounded-lg border border-ink-200 bg-white px-4 py-3 text-left shadow-card transition hover:border-accent-400 hover:bg-accent-50/40 hover:shadow-lift disabled:cursor-not-allowed disabled:opacity-60 disabled:shadow-none"
        >
          <span
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-ink-100 text-ink-700 transition-colors group-hover:bg-accent-100 group-hover:text-accent-700"
            aria-hidden="true"
          >
            <Icon className="h-4 w-4" />
          </span>
          <span className="min-w-0 flex-1">
            <span className="block text-sm font-semibold text-ink-900">{label}</span>
            <span className="block text-xs text-ink-500">{hint}</span>
          </span>
          {busy === artifact ? (
            <Spinner className="h-4 w-4" />
          ) : (
            <Download className="h-4 w-4 shrink-0 text-ink-500" aria-hidden="true" />
          )}
        </button>
      ))}
    </div>
  );
}
