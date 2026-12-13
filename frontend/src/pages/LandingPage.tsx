import {
  ArrowRight,
  Calculator,
  FileJson,
  Lock,
  MessagesSquare,
  ScanLine,
} from "lucide-react";
import { useState } from "react";
import toast from "react-hot-toast";
import { useNavigate } from "react-router-dom";

import { startSession } from "../api/client";
import { Footer } from "../components/layout/Footer";
import { Navbar } from "../components/layout/Navbar";
import { SystemStatus } from "../components/layout/SystemStatus";
import { Spinner } from "../components/ui/Spinner";
import { DropZone } from "../components/upload/DropZone";
import { FileList } from "../components/upload/FileList";
import { SampleScenarios } from "../components/upload/SampleScenarios";
import { useSessionStore } from "../store/useSessionStore";

const STEPS = [
  {
    icon: ScanLine,
    title: "Your documents are read",
    body: "Form 16, Form 26AS, bank statements and business accounts are parsed and their figures extracted.",
  },
  {
    icon: MessagesSquare,
    title: "You answer a few questions",
    body: "A short conversation surfaces deductions your paperwork does not mention, such as rent paid or an NPS contribution.",
  },
  {
    icon: Calculator,
    title: "Both regimes are computed",
    body: "Old and new are worked out in full and the one that leaves you better off is recommended, with the difference shown.",
  },
  {
    icon: FileJson,
    title: "You get a ready-to-file return",
    body: "An ITR JSON for the e-filing portal and a plain-language PDF summary of every figure and where it came from.",
  },
];

const DOCUMENTS = [
  "Form 16 (Part A and Part B)",
  "Form 26AS / AIS",
  "Bank statements",
  "Profit and loss or turnover statements",
  "Capital gains statements",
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

      <main className="flex-1">
        {/* Hero. The dark band gives the page a top edge and lets the upload
            card sit on it as the single obvious thing to do first. */}
        <div className="relative isolate overflow-hidden bg-ink-gradient">
          <div
            className="pointer-events-none absolute inset-0 opacity-[0.14]"
            style={{
              backgroundImage:
                "radial-gradient(circle at 1px 1px, #fff 1px, transparent 0)",
              backgroundSize: "22px 22px",
            }}
            aria-hidden="true"
          />
          <div className="relative mx-auto max-w-6xl px-4 pb-24 pt-12 sm:px-6 sm:pb-28 sm:pt-16">
            <div className="max-w-2xl">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-white/20 bg-white/10 px-3 py-1 text-xs font-medium text-white/90">
                <Lock className="h-3 w-3" aria-hidden="true" />
                Documents are processed on this machine
              </span>
              <h1 className="mt-5 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                File your income tax return without
                <br className="hidden sm:block" /> guessing which regime to pick.
              </h1>
              <p className="mt-4 max-w-xl text-sm leading-relaxed text-ink-200 sm:text-base">
                Upload your tax documents. We read them, find the deductions you
                have not claimed, compute both regimes in full, and hand you a
                return that is ready for the e&#8209;filing portal.
              </p>
            </div>
          </div>
        </div>

        {/* The upload card overlaps the hero so the first action is impossible
            to scroll past. `relative z-10` is what makes the overlap work: the
            hero above establishes a stacking context with `isolate`, so without
            its own context this block paints UNDERNEATH the dark band and the
            top of both cards is swallowed by it. */}
        <div className="relative z-10 mx-auto -mt-16 w-full max-w-6xl px-4 sm:px-6">
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
            <div className="animate-fade-up surface-raised p-5 sm:p-6">
              <SystemStatus />

              <div className="flex items-baseline justify-between gap-4">
                <h2 className="text-base font-semibold tracking-tight text-ink-900">
                  Upload your documents
                </h2>
                {files.length > 0 && (
                  <span className="tabular text-xs font-medium text-ink-500">
                    {files.length} selected
                  </span>
                )}
              </div>

              <div className="mt-4 space-y-4">
                <DropZone
                  onFilesAdded={(added) =>
                    setFiles((current) => [...current, ...added])
                  }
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
                  className="btn-primary w-full py-3 text-[0.9375rem]"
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

                {files.length === 0 && (
                  <p className="text-center text-xs text-ink-500">
                    Add at least one document to begin.
                  </p>
                )}

                {/* Replaces whatever is staged rather than appending, so
                    pressing both examples in turn does not file one return
                    containing a salaried AND a business taxpayer. */}
                <SampleScenarios onLoad={setFiles} disabled={starting} />
              </div>
            </div>

            <aside className="surface p-5">
              <h2 className="eyebrow">What you can upload</h2>
              <ul className="mt-3 space-y-2">
                {DOCUMENTS.map((doc) => (
                  <li key={doc} className="flex gap-2.5 text-sm text-ink-700">
                    <span
                      className="mt-[0.4375rem] h-1.5 w-1.5 shrink-0 rounded-full bg-accent-400"
                      aria-hidden="true"
                    />
                    {doc}
                  </li>
                ))}
              </ul>
              <p className="mt-4 border-t border-ink-100 pt-4 text-xs leading-relaxed text-ink-500">
                Partial paperwork is fine. Anything missing is asked about
                during the conversation, and every figure is traced back to the
                document it came from.
              </p>
            </aside>
          </div>

          {/* How it works. Four steps as cards rather than a numbered list --
              the list read as placeholder copy. */}
          <section className="mt-14" aria-labelledby="how-it-works">
            <h2
              id="how-it-works"
              className="text-lg font-semibold tracking-tight text-ink-900"
            >
              How it works
            </h2>
            <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {STEPS.map((step, index) => (
                <div key={step.title} className="surface flex flex-col p-5">
                  <div className="flex items-center gap-2.5">
                    <span
                      className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-ink-100 text-ink-700"
                      aria-hidden="true"
                    >
                      <step.icon className="h-4 w-4" />
                    </span>
                    <span className="tabular eyebrow">
                      Step {index + 1}
                    </span>
                  </div>
                  <h3 className="mt-3.5 text-sm font-semibold text-ink-900">
                    {step.title}
                  </h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-ink-500">
                    {step.body}
                  </p>
                </div>
              ))}
            </div>
          </section>
        </div>
      </main>

      <Footer />
    </div>
  );
}
