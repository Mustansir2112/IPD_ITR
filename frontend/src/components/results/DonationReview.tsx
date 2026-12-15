import { useState } from "react";
import { formatINR } from "../../lib/format";
import type { DonationInterrupt } from "../../types";

interface Props {
  interrupt: DonationInterrupt;
  submitting: boolean;
  onAnswer: (answer: Record<string, unknown>) => void;
}

export function DonationReview({ interrupt, submitting, onAnswer }: Props) {
  const [amount, setAmount] = useState(String(interrupt.reported_amount));
  const [mode, setMode] = useState("");
  const overCashLimit = mode === "cash" && Number(amount) > interrupt.cash_limit;
  const fieldStyle = "mt-1 w-full rounded-lg border border-ink-200 bg-white px-3 py-2 text-sm";

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    onAnswer({
      action: "claim",
      amount,
      payment_mode: mode,
      category: data.get("category"),
      confirmed: data.has("confirmed"),
    });
  }

  return (
    <form onSubmit={submit} className="space-y-4 text-sm text-ink-800">
      <h2 className="text-lg font-semibold">Review your Section {interrupt.section ?? "80G"} donation</h2>
      <p>
        The interview recorded {formatINR(interrupt.reported_amount)}. Only the old regime
        allows this deduction. Check the payment and category against your records.
      </p>
      <button type="button" disabled={submitting} onClick={() => onAnswer({ action: "exclude" })}
        className="btn-secondary w-full">
        Continue without claiming {interrupt.section ?? "80G"}
      </button>
      <p className="text-xs leading-relaxed text-ink-600">
        You can skip a mistaken entry, an in-kind gift or an uncertain claim. To include a donation,
        enter one payment or combine non-cash payments in the same category.
      </p>
      <label className="block">
        Amount donated (₹)
        <input type="number" required min="0.01" step="0.01" value={amount}
          onChange={(event) => setAmount(event.target.value)} className={fieldStyle} />
      </label>
      <label className="block">
        Payment method
        <select required className={fieldStyle} value={mode} onChange={(event) => setMode(event.target.value)}>
          <option value="">Select payment method</option>
          <option value="non_cash">Bank transfer, cheque or other non-cash payment</option>
          <option value="cash">Cash</option>
        </select>
      </label>
      {overCashLimit && (
        <p role="alert" className="text-payable-text">
          Cash donations over {formatINR(interrupt.cash_limit)} are ineligible. Continue without claiming {interrupt.section ?? "80G"}.
        </p>
      )}
      <label className="block">
        {interrupt.section === "133" ? "Section 133" : "Schedule 80G"} category
        <select name="category" required defaultValue="" className={fieldStyle}>
          <option value="">Select a category</option>
          <option value="A">A · 100% without qualifying limit</option>
          <option value="B">B · 50% without qualifying limit</option>
          <option value="C">C · 100% with qualifying limit</option>
          <option value="D">D · 50% with qualifying limit</option>
        </select>
      </label>
      <label className="flex items-start gap-2">
        <input type="checkbox" name="confirmed" required className="mt-1" />
        I verified the recipient’s eligibility and donation category for this payment.
      </label>
      <button className="btn-primary w-full" disabled={submitting || overCashLimit}>
        Include in old-regime comparison
      </button>
    </form>
  );
}
