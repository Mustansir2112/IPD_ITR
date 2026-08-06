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
    <div className="grid gap-3 sm:grid-cols-2">
      {buttons.map(({ artifact, Icon, label, hint }) => (
        <button
          key={artifact}
          type="button"
          onClick={() => handle(artifact)}
          disabled={busy !== null}
          className="flex items-center gap-3 rounded-lg border border-ink-200 bg-white px-4 py-3 text-left transition-colors hover:border-ink-300 hover:bg-ink-50 disabled:cursor-not-allowed disabled:opacity-60"
        >
          <Icon className="h-5 w-5 shrink-0 text-ink-700" aria-hidden="true" />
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
