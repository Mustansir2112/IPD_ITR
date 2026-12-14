import { Info } from "lucide-react";

export function Footer() {
  return (
    <footer className="mt-12 border-t border-ink-200 bg-white">
      <div className="mx-auto flex max-w-6xl items-start gap-3 px-4 py-5 sm:px-6">
        <Info
          className="mt-0.5 h-4 w-4 shrink-0 text-ink-400"
          aria-hidden="true"
        />
        <p className="text-xs leading-relaxed text-ink-500">
          Figures are computed for Financial Year 2024&#8209;25 (Assessment Year
          2025&#8209;26) from the documents you provided.{" "}
          <span className="font-medium text-ink-700">
            Review this draft and confirm eligibility in the official filing utility.
          </span>{" "}
          This tool does not submit anything to the Income Tax Department on
          your behalf.
        </p>
      </div>
    </footer>
  );
}
