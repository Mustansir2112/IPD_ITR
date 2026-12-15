/** TypeScript mirrors of the Python state. Field names match ITRState exactly
 *  so a value can be traced from a node straight through to the screen. */

export type Regime = "old" | "new";

export type TaxpayerType = "salaried" | "business" | "professional" | "mixed";

export type ItrFormType = "ITR-1" | "ITR-2" | "ITR-3" | "ITR-4";

export type SessionStatus =
  | "blocked"
  | "processing"
  | "waiting_for_input"
  | "complete"
  | "error";

export type InterruptType = InterruptData["type"];

export interface TaxPolicy {
  tax_period: string;
  period_label: string;
  policy_id: string;
  legislation: string;
  sections: Record<string, string>;
  assessment_year?: string | null;
  sources: string[];
}

export interface TaxBreakdown extends Partial<TaxPolicy> {
  rebate?: number;
  rebate_relief?: number;
  total_paid?: number;
  tcs?: number;
  advance_only?: number;
  self_assessment_tax?: number;
  employer_nps?: number;
  lta_exemption?: number;
  special_rate_income?: number;
  slab_gains?: number;
  total_gross_income?: number;
  capital_gains_breakdown?: {total_gains: number; equity_stcg_tax: number; equity_ltcg_tax: number;
    property_ltcg_tax: number; debt_ltcg_tax: number; basic_exemption_used: number};
  chapter_via?: Partial<Record<"donations_80g" | "employee_nps" | "investments" | "health_insurance_self" | "health_insurance_parents" | "nps_additional" | "education_loan_interest" | "interest_deduction" | "home_loan_interest", number>>;
  gross_salary: number;
  business_income: number | null;
  other_income: number;
  gross_total_income: number;
  total_deductions: number;
  taxable_income: number;
  total_income_including_gains?: number;
  tax_on_income: number;
  rebate_87a: number;
  tax_after_rebate: number;
  cess: number;
  total_tax_liability: number;
  tds_already_paid: number;
  advance_tax_paid: number;
  capital_gains_tax?: number;
  standard_deduction?: number;
  hra_exemption?: number;
  professional_tax?: number;
  salary_income?: number;
  slab_breakdown?: { amount: number; rate: number; tax: number }[];
  surcharge?: number;
  surcharge_rate?: number;
  surcharge_before_relief?: number;
  marginal_relief?: number;
  /** Positive means tax is owed, negative means a refund is due. */
  net_payable_or_refund: number;
}

export interface OptimizationSuggestion {
  source_url?: string;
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
  demo_amount?: boolean;
  max_questions: number;
}

export interface RegimeInterrupt {
  policy?: TaxPolicy;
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
  values: Record<string, string | number | null>;
  kinds: Record<string, string>;
  required_fields?: string[];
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

export interface DonationInterrupt {
  section?: string;
  type: "donation_review";
  reported_amount: number;
  cash_limit: number;
}

export interface ClaimReview {
  type: "claim_review";
  items: {label: string; amount: string | number}[];
  housing: boolean;
  policy: string;
}

export type InterruptData =
  | ClaimReview
  | DonationInterrupt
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
  policy?: TaxPolicy;
  can_review_donation?: boolean;
  status: SessionStatus;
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
