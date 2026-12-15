from __future__ import annotations

from typing import Annotated, List, Literal, Optional, TypedDict

from tax.policies import DEFAULT, get_policy
from langgraph.graph.message import add_messages


class ITRState(TypedDict):

    # -- Session --------------------------------------------------------------
    session_id: str
    demo_mode: bool
    tax_period: str
    policy_id: str
    legislation: str
    schema_version: int
    financial_year: str
    assessment_year: str | None
    resident: bool
    age_group: str | None
    government_employer: bool
    evidence: List[dict]
    rule_sources: List[dict]
    uploaded_file_paths: List[str]

    # -- Identity ---------------------------------------------------------------
    user_pan: Optional[str]
    identity_verified: bool

    # -- Raw ingestion -----------------------------------------------------------
    raw_documents: List[dict]

    # -- Parsed salaried data -------------------------------------------------------
    form16_parta: Optional[dict]
    form16_partb: Optional[dict]
    non_salary_certificate: Optional[dict]
    form26as: Optional[dict]
    bank_analysis: Optional[dict]
    # An employer's salary certificate / income-proof letter. Not a Form 16 --
    # it carries a monthly figure and no Chapter VI-A breakup -- but for a
    # taxpayer whose employer never issued a Form 16 it is the only evidence of
    # salary there is, and dropping it filed a return showing no income.
    salary_certificate: Optional[dict]
    form16_available: bool

    # -- Parsed business data ---------------------------------------------------------
    taxpayer_type: Optional[Literal["salaried", "business", "professional", "mixed"]]
    gross_receipts: Optional[float]
    digital_receipts: Optional[float]
    cash_receipts: Optional[float]
    net_profit: Optional[float]
    business_type: Optional[str]
    presumptive_eligible: Optional[bool]
    presumptive_opt_in: Optional[bool]
    presumptive_scheme: Optional[str]
    presumptive_income: Optional[float]
    pl_statement: Optional[dict]
    capital_gains: Optional[dict]

    # -- ITR form -----------------------------------------------------------------
    itr_form_type: Optional[Literal["ITR-1", "ITR-2", "ITR-3", "ITR-4"]]

    # -- Extraction confidence -------------------------------------------------------
    extraction_confidence: Optional[dict]
    low_confidence_fields: List[str]

    # -- Deduction discovery ------------------------------------------------------------
    deduction_profile: Optional[dict]
    deduction_discovery_complete: bool

    # -- Validation ---------------------------------------------------------------------
    validation_flags: List[dict]
    tds_mismatch_detected: bool
    tds_mismatch_amount: Optional[float]

    # -- Tax computation ------------------------------------------------------------------
    old_regime: Optional[dict]
    new_regime: Optional[dict]
    optimization_suggestions: List[dict]

    # -- Regime recommendation --------------------------------------------------------------
    recommended_regime: Optional[Literal["old", "new"]]
    recommendation_reason: Optional[str]

    # -- User decisions -----------------------------------------------------------------------
    user_chosen_regime: Optional[Literal["old", "new"]]
    user_accepted_suggestions: List[str]
    user_confirmed_low_confidence: bool

    # -- Business track flags -------------------------------------------------------------------
    presumptive_opt_in_confirmed: bool

    # -- Final results --------------------------------------------------------------------------
    final_tax_breakdown: Optional[dict]
    itr_json_payload: Optional[dict]
    audit_trail: List[str]
    rag_context_used: Optional[str]
    payment_amount: Optional[float]
    payment_completed: bool
    final_outputs_ready: bool

    # -- Human-in-the-loop conversation (appends, never overwrites) -----------------------------
    messages: Annotated[List, add_messages]

    # -- Error tracking -----------------------------------------------------------------------
    errors: List[str]
    current_phase: str


def make_initial_state(session_id: str, uploaded_file_paths: List[str], tax_period: str = DEFAULT,
                       resident: bool = True, age_group: str | None = None, government_employer: bool = False) -> dict:
    policy = get_policy(tax_period)
    policy.slabs("old", age_group, resident)
    return {
        "tax_period": policy.key, "policy_id": policy.metadata()["policy_id"],
        "legislation": policy.law, "schema_version": policy.metadata()["schema_version"],
        "resident": resident, "age_group": age_group, "government_employer": government_employer,
        "evidence": [], "rule_sources": [],
        "demo_mode":                     False,
        "session_id":                    session_id,
        "assessment_year":               policy.assessment,
        "financial_year":                policy.year,
        "uploaded_file_paths":           uploaded_file_paths,
        "user_pan":                      None,
        "identity_verified":             False,
        "raw_documents":                 [],
        "form16_parta":                  None,
        "form16_partb":                  None,
        "non_salary_certificate": None,
        "form26as":                      None,
        "bank_analysis":                 None,
        "salary_certificate":            None,
        "form16_available":              False,
        "taxpayer_type":                 None,
        "gross_receipts":                None,
        "digital_receipts":              None,
        "cash_receipts":                 None,
        "net_profit":                    None,
        "business_type":                 None,
        "presumptive_eligible":          None,
        "presumptive_opt_in":             None,
        "presumptive_scheme":             None,
        "presumptive_income":            None,
        "pl_statement":                  None,
        "capital_gains":                 None,
        "itr_form_type":                 None,
        "extraction_confidence":         None,
        "low_confidence_fields":         [],
        "deduction_profile":             None,
        "deduction_discovery_complete":  False,
        "validation_flags":              [],
        "tds_mismatch_detected":         False,
        "tds_mismatch_amount":           None,
        "old_regime":                    None,
        "new_regime":                    None,
        "optimization_suggestions":      [],
        "recommended_regime":            None,
        "recommendation_reason":         None,
        "user_chosen_regime":            None,
        "user_accepted_suggestions":     [],
        "user_confirmed_low_confidence": False,
        "presumptive_opt_in_confirmed":  False,
        "final_tax_breakdown":           None,
        "itr_json_payload":              None,
        "audit_trail":                   [],
        "rag_context_used":              None,
        "payment_amount":                None,
        "payment_completed":             False,
        "final_outputs_ready":           False,
        "messages":                      [],
        "errors":                        [],
        "current_phase":                 "initialized",
    }
