import {
  ArrowRight,
  Calculator,
  FileJson,
  MessagesSquare,
  ScanLine,
} from "lucide-react";
import axios from "axios";
import { useEffect, useState } from "react";
import toast from "react-hot-toast";
import { useNavigate } from "react-router-dom";

import type { TaxPolicy } from "../types";
import { getPolicies, startSession } from "../api/client";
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
    body: "Salary certificates, annual tax statements, bank statements and business accounts are parsed and their figures extracted.",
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
    title: "Review your draft computation",
    body: "A structured computation export and a plain-language PDF summary of every figure and where it came from.",
  },
];

const DOCUMENTS = [
  "Form 16 or Form 130 (salary)",
  "Form 26AS or Form 168",
  "Bank statements",
  "Profit and loss or turnover statements",
  "Capital gains statements",
];

export function LandingPage() {
  const [policies, setPolicies] = useState<TaxPolicy[]>([]);
  const [period, setPeriod] = useState("");
  const [resident, setResident] = useState("true");
  const [age, setAge] = useState("below_60");
  const [government, setGovernment] = useState(false);
  const policy = policies.find((item) => item.tax_period === period);
  useEffect(() => {
    let active = true;
    getPolicies().then((data) => {
      if (active) {
        setPolicies(data.policies);
        setPeriod(data.default);
      }
    }).catch(() => toast.error("Unable to load tax periods. Check the backend and reload."));
    return () => { active = false; };
  }, []);
  const field = "mt-1 block w-full min-w-0 rounded-lg border border-ink-200 bg-white p-2 text-sm";
  const [files, setFiles] = useState<File[]>([]);
  const [starting, setStarting] = useState(false);
  const setSessionId = useSessionStore((s) => s.setSessionId);
  const navigate = useNavigate();

  async function handleStart() {
    if (files.length === 0) return;
    setStarting(true);
    try {
      const { session_id } = await startSession(files, {
        tax_period: period, resident, age_group: age, government_employer: String(government),
      });
      setSessionId(session_id);
      navigate(`/processing/${session_id}`);
    } catch (error) {
      const message =
        axios.isAxiosError(error) && typeof error.response?.data?.detail === "string"
          ? error.response.data.detail : "Could not start the session. Check the backend and try again.";
      toast.error(message);
      setStarting(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col">
      <Navbar />

      <main className="flex-1">
        <header className="border-b border-ink-200 bg-white">
          <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-12">
            <p className="eyebrow text-accent-700">Income tax · {policy?.period_label}</p>
            <h1 className="mt-3 max-w-2xl text-4xl font-semibold tracking-tight text-ink-900 sm:text-5xl">
              Prepare your return
            </h1>
            <p className="mt-3 max-w-2xl leading-relaxed text-ink-700">
              Compare both regimes for salary, business or professional income. Review the
              extracted figures, choose a regime and download your draft computation.
            </p>
          </div>
        </header>
        <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6">
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
            <div className="animate-fade-up surface-raised p-5 sm:p-6">
              <SystemStatus />
              <fieldset disabled={starting} className="mb-6 space-y-3 border-b border-ink-200 pb-5 text-sm text-ink-700">
                <legend className="mb-2 font-semibold text-ink-900">Return details</legend>
                <label className="block">Tax period
                  <select className={field} value={period} onChange={e => setPeriod(e.target.value)}>
                    {policies.map(item => <option key={item.tax_period} value={item.tax_period}>
                      {item.period_label} · {item.legislation}
                    </option>)}
                  </select>
                </label>
                <div className="grid gap-3 sm:grid-cols-2">
                  <label>Residential status
                    <select className={field} value={resident} onChange={e => setResident(e.target.value)}>
                      <option value="true">Resident individual</option><option value="false">Non-resident individual</option>
                    </select>
                  </label>
                  <label>Age at period end
                    <select className={field} value={age} onChange={e => setAge(e.target.value)}>
                      <option value="below_60">Below 60</option><option value="senior">60 to 79</option>
                      <option value="super_senior">80 or older</option>
                    </select>
                  </label>
                </div>
                <label className="flex items-center gap-2">
                  <input type="checkbox" checked={government} onChange={e => setGovernment(e.target.checked)} />
                  Central or state government employer
                </label>
                <p className="text-xs text-ink-500">Use documents from one period. Confirm residence and age before starting.</p>
              </fieldset>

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
                  disabled={!policy || files.length === 0 || starting}
                  className="btn-primary w-full py-3 text-[0.9375rem]"
                >
                  {starting ? (
                    <>
                      <Spinner className="h-4 w-4 text-white" />
                      Starting
                    </>
                  ) : (
                    <>
                      Start preparing return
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
                <p className="text-xs text-ink-500">
                  The business example matches the selected tax period. The salaried and extraction examples use FY 2024–25.
                </p>
                <SampleScenarios taxPeriod={period} onLoad={(loaded, targetPeriod) => { setPeriod(targetPeriod); setFiles(loaded); }} disabled={starting || !policy} />
              </div>
            </div>

            <aside className="surface p-5">
              <h2 className="eyebrow">Supported PDFs</h2>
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
                Use up to 10 PDFs for one resident taxpayer. Each file can be up to 10 MiB, with a 32 MiB limit per batch. Review missing fields and validation messages before using the draft.
              </p>
              <h3 className="eyebrow mt-5">Privacy</h3>
              <p className="mt-2 text-xs leading-relaxed text-ink-700">
                Live mode processes PDFs locally and sends interview answers and selected document
                details to configured cloud providers. Offline mode accepts synthetic examples only.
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
