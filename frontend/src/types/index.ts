/** TypeScript mirrors of the Python state. Field names match ITRState exactly
 *  so a value can be traced from a node straight through to the screen. */

export type Regime = "old" | "new";

export type TaxpayerType = "salaried" | "business" | "professional" | "mixed";

export type ItrFormType = "ITR-1" | "ITR-2" | "ITR-3" | "ITR-4";

export type SessionStatus =
  | "processing"
  | "waiting_for_input"
  | "complete"
  | "error";

/** Four types, not three. The architecture document omits presumptive_opt_in,
 *  which nb03 raises on the business track. */
export type InterruptType =
  | "deduction_discovery"
  | "regime_selection"
  | "confidence_confirmation"
  | "presumptive_opt_in";

export interface TaxBreakdown {
  gross_total_income: number;
  total_deductions: number;
  taxable_income: number;
  tax_on_income: number;
  rebate_87a: number;
  tax_after_rebate: number;
  cess: number;
  total_tax_liability: number;
  tds_already_paid: number;
  advance_tax_paid: number;
  capital_gains_tax?: number;
  standard_deduction?: number;
  surcharge?: number;
  surcharge_rate?: number;
  surcharge_before_relief?: number;
  marginal_relief?: number;
  /** Positive means tax is owed, negative means a refund is due. */
  net_payable_or_refund: number;
}

export interface OptimizationSuggestion {
  section: string;
  description?: string;
  gap?: number;
  additional_tax_saved?: number;
  suggested_instruments?: string[];
}

export interface ValidationFlag {
  field: string;
  issue: string;
  severity: "error" | "warning" | "info" | string;
}

export interface DiscoveryInterrupt {
  type: "deduction_discovery";
  question: string;
  question_number: number;
  max_questions: number;
}

export interface RegimeInterrupt {
  type: "regime_selection";
  recommended_regime: Regime;
  recommendation_reason: string;
  estimated_saving: number;
  old_regime_summary: Partial<TaxBreakdown>;
  new_regime_summary: Partial<TaxBreakdown>;
  optimization_suggestions?: OptimizationSuggestion[];
}

export interface ConfidenceInterrupt {
  type: "confidence_confirmation";
  fields: string[];
  message: string;
}

export interface PresumptiveInterrupt {
  type: "presumptive_opt_in";
  scheme: string;
  gross_receipts: number;
  presumptive_income: number;
  actual_net_profit: number | null;
  message: string;
}

export type InterruptData =
  | DiscoveryInterrupt
  | RegimeInterrupt
  | ConfidenceInterrupt
  | PresumptiveInterrupt;

/** One Server-Sent Event from GET /sessions/{id}/events. */
export interface SessionEvent {
  phase: string;
  percent: number;
  status: SessionStatus;
  audit_trail: string[];
  errors: string[];
  interrupt_data: InterruptData | null;
  /** Echoed back on resume so a reconnect cannot answer the same question twice. */
  interrupt_id: string | null;
}

export interface StartSessionResponse {
  session_id: string;
  status: string;
  files_received: number;
}

export interface ResultsResponse {
  session_id: string;
  final_outputs_ready: boolean;
  itr_form_type: ItrFormType | null;
  taxpayer_type: TaxpayerType | null;
  user_pan: string | null;
  recommended_regime: Regime | null;
  recommendation_reason: string | null;
  user_chosen_regime: Regime | null;
  old_regime: TaxBreakdown | null;
  new_regime: TaxBreakdown | null;
  final_tax_breakdown: TaxBreakdown | null;
  optimization_suggestions: OptimizationSuggestion[];
  user_accepted_suggestions: string[];
  validation_flags: ValidationFlag[];
  itr_json_payload: Record<string, unknown> | null;
  audit_trail: string[];
  payment_amount: number | null;
  errors: string[];
}

export interface HealthResponse {
  status: string;
  groq: boolean;
  gemini: boolean;
  ollama: boolean;
  models: string[];
  groq_models: string[];
  /** Configured Groq models the platform no longer serves. */
  retired_models: string[];
}
