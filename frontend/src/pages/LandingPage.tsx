import { ArrowRight } from "lucide-react";
import { useState } from "react";
import toast from "react-hot-toast";
import { useNavigate } from "react-router-dom";

import { startSession } from "../api/client";
import { Footer } from "../components/layout/Footer";
import { Navbar } from "../components/layout/Navbar";
import { SystemStatus } from "../components/layout/SystemStatus";
import { Card } from "../components/ui/Card";
import { Spinner } from "../components/ui/Spinner";
import { DropZone } from "../components/upload/DropZone";
import { FileList } from "../components/upload/FileList";
import { useSessionStore } from "../store/useSessionStore";

const STEPS = [
  "Your documents are read and their figures extracted",
  "You answer a few questions about deductions you may have missed",
  "Both tax regimes are computed and the better one recommended",
  "A ready-to-file ITR JSON and a summary PDF are generated",
];

export function LandingPage() {
  const [files, setFiles] = useState<File[]>([]);
  const [starting, setStarting] = useState(false);
  const setSessionId = useSessionStore((s) => s.setSessionId);
  const navigate = useNavigate();

  async function handleStart() {
    if (files.length === 0) return;
    setStarting(true);
    try {
      const { session_id } = await startSession(files);
      setSessionId(session_id);
      navigate(`/processing/${session_id}`);
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "Could not start the session.";
      toast.error(message);
      setStarting(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col">
      <Navbar />
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-8 sm:px-6 sm:py-10">
        <SystemStatus />
        <h1 className="text-2xl font-semibold tracking-tight text-ink-900">
          File your income tax return
        </h1>
        <p className="mt-2 text-sm leading-relaxed text-ink-500">
          Upload your tax documents and we will read them, find deductions you
          may have missed, and work out whether the old or new regime leaves you
          better off.
        </p>

        <div className="mt-8 space-y-4">
          <DropZone
            onFilesAdded={(added) => setFiles((current) => [...current, ...added])}
            currentCount={files.length}
            disabled={starting}
          />

          <FileList
            files={files}
            onRemove={(index) =>
              setFiles((current) => current.filter((_, i) => i !== index))
            }
          />

          <button
            type="button"
            onClick={handleStart}
            disabled={files.length === 0 || starting}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-ink-700 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-ink-900 disabled:cursor-not-allowed disabled:bg-ink-300"
          >
            {starting ? (
              <>
                <Spinner className="h-4 w-4 text-white" />
                Starting
              </>
            ) : (
              <>
                Start filing
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </>
            )}
          </button>
        </div>

        <Card title="What happens next" className="mt-8">
          <ol className="space-y-2.5">
            {STEPS.map((step, index) => (
              <li key={step} className="flex gap-3 text-sm text-ink-700">
                <span className="tabular flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-ink-100 text-xs font-semibold text-ink-700">
                  {index + 1}
                </span>
                {step}
              </li>
            ))}
          </ol>
        </Card>
      </main>
      <Footer />
    </div>
  );
}
