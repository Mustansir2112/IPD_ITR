import { Send } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import type { DiscoveryInterrupt } from "../../types";
import { Spinner } from "../ui/Spinner";

interface ChatTurn {
  question: string;
  answer: string;
}

export function DiscoveryChat({
  interrupt,
  history,
  onAnswer,
  submitting,
}: {
  interrupt: DiscoveryInterrupt;
  history: ChatTurn[];
  onAnswer: (answer: string) => void;
  submitting: boolean;
}) {
  const [draft, setDraft] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  // A new question should be immediately answerable without reaching for the
  // mouse, since this is a rapid back-and-forth.
  useEffect(() => {
    setDraft("");
    inputRef.current?.focus();
  }, [interrupt.question]);

  function submit(event: React.FormEvent) {
    event.preventDefault();
    const answer = draft.trim();
    if (!answer || submitting) return;
    onAnswer(answer);
  }

  return (
    <div className="flex flex-col">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-sm font-semibold tracking-tight text-ink-900">
          A few questions about your deductions
        </h2>
        <span className="tabular text-xs text-ink-500">
          Question {interrupt.question_number} of up to {interrupt.max_questions}
        </span>
      </div>

      <div className="max-h-64 space-y-3.5 overflow-y-auto pr-1">
        {history.map((turn, index) => (
          <div key={index} className="space-y-2">
            <p className="w-fit max-w-[85%] rounded-xl rounded-tl-sm border border-ink-200 bg-white px-3.5 py-2 text-sm leading-relaxed text-ink-700 shadow-card">
              {turn.question}
            </p>
            <p className="ml-auto w-fit max-w-[85%] rounded-xl rounded-tr-sm bg-ink-700 px-3.5 py-2 text-sm leading-relaxed text-white">
              {turn.answer}
            </p>
          </div>
        ))}
      </div>

      <div className="mt-4 rounded-xl border border-accent-200 bg-accent-50 px-4 py-3.5">
        <p className="text-sm font-medium leading-relaxed text-ink-900">
          {interrupt.question}
        </p>
      </div>

      <form onSubmit={submit} className="mt-3 flex gap-2">
        <input
          ref={inputRef}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          disabled={submitting}
          // The question itself is the label; a generic "answer" would give a
          // screen-reader user no idea what is being asked.
          aria-label={`Your answer to: ${interrupt.question}`}
          autoComplete="off"
          placeholder="Type your answer, or say you have none"
          className="flex-1 rounded-lg border border-ink-200 bg-white px-3.5 py-2.5 text-sm text-ink-900 shadow-card outline-none transition placeholder:text-ink-400 focus:border-accent-400 disabled:bg-ink-50"
        />
        <button
          type="submit"
          disabled={!draft.trim() || submitting}
          className="btn-primary px-4 py-2.5"
        >
          {submitting ? (
            <Spinner className="h-4 w-4 text-white" />
          ) : (
            <Send className="h-4 w-4" aria-hidden="true" />
          )}
          Send
        </button>
      </form>
      <p className="mt-2 text-xs text-ink-500">
        {interrupt.demo_amount ? "Enter an annual rupee amount." : "Answer in plain language and include the period for each amount."}
      </p>
    </div>
  );
}
