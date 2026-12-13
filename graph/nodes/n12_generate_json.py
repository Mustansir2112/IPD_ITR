from graph.nodes._income import derive_other_income
from graph.state import ITRState
from tax.capital_gains import normalise_capital_gains
from tax.deductions import (
    MAX_80C,
    MAX_80CCD_1B,
    MAX_80D_PARENTS,
    MAX_80D_PARENTS_SENIOR,
    MAX_80D_SELF_FAMILY,
    MAX_80D_SELF_FAMILY_SENIOR,
    MAX_SECTION_24,
    STANDARD_DEDUCTION_NEW,
    STANDARD_DEDUCTION_OLD,
)

# This node deliberately uses no LLM.
#
# The architecture assigns the state-to-schema mapping to groq_fast, but this
# payload is the document that actually gets filed with the income tax
# department. Every value in it is a rupee figure that the tax engine already
# computed correctly, and asking a language model to copy those figures into a
# new shape introduces a chance of silently altering one. That would violate
# the project's own rule that no LLM ever touches a number. A dict literal is
# also faster, free, and deterministic, so there is nothing to gain by the
# round trip. The LLM-authored prose lives in n10 and n14 where it belongs.


def _num(value) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return round(float(value), 2)
    return 0.0


def generate_json(state: ITRState) -> dict:
    audit = list(state.get("audit_trail") or [])

    breakdown = state.get("final_tax_breakdown") or {}
    profile = state.get("deduction_profile") or {}
    form16 = state.get("form16_partb") or {}
    capital_gains = normalise_capital_gains(state.get("capital_gains") or {})
    parta = state.get("form16_parta") or {}
    form26as = state.get("form26as") or {}
    bank = state.get("bank_analysis") or {}

    regime = state.get("user_chosen_regime") or state.get("recommended_regime") or "new"
    is_old = regime == "old"

    gross_salary = _num(form16.get("gross_salary") or bank.get("estimated_annual_gross"))
    standard_deduction = float(STANDARD_DEDUCTION_OLD if is_old else STANDARD_DEDUCTION_NEW)

    self_cap = (
        MAX_80D_SELF_FAMILY_SENIOR if profile.get("self_senior_citizen")
        else MAX_80D_SELF_FAMILY
    )
    parents_cap = (
        MAX_80D_PARENTS_SENIOR if profile.get("parents_senior_citizen")
        else MAX_80D_PARENTS
    )

    # Chapter VI-A amounts are reported at the capped figure actually allowed,
    # not the raw amount the taxpayer invested.
    deductions_via = {
        "Section80C": min(_num(profile.get("total_80c")), MAX_80C),
        "Section80CCD1B": min(_num(profile.get("nps_additional")), MAX_80CCD_1B),
        "Section80D_SelfFamily": min(_num(profile.get("health_insurance_self")), self_cap),
        "Section80D_Parents": min(_num(profile.get("health_insurance_parents")), parents_cap),
        "Section24b_HomeLoanInterest": min(
            _num(profile.get("home_loan_interest")), MAX_SECTION_24
        ),
        "Section80G_Donations": _num(profile.get("donations_80g")),
        "Section80E_EducationLoanInterest": _num(profile.get("education_loan_interest")),
    } if is_old else {
        # The new regime allows none of these, so they are reported as nil
        # rather than omitted -- an absent key reads as "not disclosed".
        "Section80C": 0.0,
        "Section80CCD1B": 0.0,
        "Section80D_SelfFamily": 0.0,
        "Section80D_Parents": 0.0,
        "Section24b_HomeLoanInterest": 0.0,
        "Section80G_Donations": 0.0,
        "Section80E_EducationLoanInterest": 0.0,
    }
    deductions_via["TotalChapterVIA"] = round(sum(deductions_via.values()), 2)

    net_payable = _num(breakdown.get("net_payable_or_refund"))

    payload = {
        "FilingInformation": {
            "AssessmentYear": state.get("assessment_year"),
            "FinancialYear": state.get("financial_year"),
            "PAN": state.get("user_pan"),
            "ITRFormType": state.get("itr_form_type"),
            "TaxRegimeOpted": "OLD" if is_old else "NEW",
            "TaxpayerType": state.get("taxpayer_type") or "salaried",
            "IdentityVerified": state.get("identity_verified"),
            "EmployerName": parta.get("employer_name"),
            "EmployerTAN": parta.get("employer_tan"),
        },
        "IncomeDetails": {
            "GrossSalary": gross_salary,
            "BasicSalary": _num(form16.get("basic_salary")),
            "HRAReceived": _num(form16.get("hra_received")),
            "HRAExemptionSection10_13A": _num(profile.get("hra_exemption_calculated")) if is_old else 0.0,
            "StandardDeductionSection16ia": standard_deduction,
            "ProfessionalTaxSection16iii": _num(form16.get("professional_tax")) if is_old else 0.0,
            "IncomeFromSalary": _num(breakdown.get("gross_total_income")),
            "IncomeFromOtherSources": derive_other_income(profile),
            "GrossTotalIncome": _num(breakdown.get("gross_total_income")),
        },
        # Schedule CG has to state the two halves of FY 2025-26 separately:
        # the rates changed on 23 July 2024, so a single combined figure cannot
        # be reconciled against the tax charged on it.
        "ScheduleCapitalGains": {
            "EquitySTCG_111A_UpTo22Jul2024": _num(capital_gains.get("equity_stcg_before_23jul")),
            "EquitySTCG_111A_From23Jul2024": _num(capital_gains.get("equity_stcg_from_23jul"))
                                             or _num(capital_gains.get("equity_stcg")),
            "EquityLTCG_112A_UpTo22Jul2024": _num(capital_gains.get("equity_ltcg_before_23jul")),
            "EquityLTCG_112A_From23Jul2024": _num(capital_gains.get("equity_ltcg_from_23jul"))
                                             or _num(capital_gains.get("equity_ltcg")),
            "PropertyLTCG_112_UpTo22Jul2024": _num(capital_gains.get("property_ltcg_before_23jul")),
            "PropertyLTCG_112_From23Jul2024": _num(capital_gains.get("property_ltcg_from_23jul"))
                                              or _num(capital_gains.get("property_ltcg")),
            "DebtLTCG_112_UpTo22Jul2024": _num(capital_gains.get("debt_ltcg_before_23jul")),
            "DebtLTCG_112_From23Jul2024": _num(capital_gains.get("debt_ltcg_from_23jul"))
                                          or _num(capital_gains.get("debt_ltcg")),
            # Charged at slab rates rather than a special one, so these sit
            # inside total income rather than in the special-rate pot.
            "PropertySTCG_SlabRated": _num(capital_gains.get("property_stcg")),
            "DebtSTCG_SlabRated_Section50AA": _num(capital_gains.get("debt_stcg")),
            "Section112AExemptionClaimed": _num(breakdown.get("section_112a_exemption_used")),
            "IndexationOptionUsed": bool(breakdown.get("indexation_option_used")),
            "PeriodSplitAssumed": bool(breakdown.get("capital_gains_dates_assumed")),
        },
        "DeductionsVI_A": deductions_via,
        "TaxComputation": {
            "TotalIncome": _num(breakdown.get("taxable_income")),
            "TaxOnTotalIncome": _num(breakdown.get("tax_on_income")),
            "RebateSection87A": _num(breakdown.get("rebate_87a")),
            "TaxAfterRebate": _num(breakdown.get("tax_after_rebate")),
            "CapitalGainsTax": _num(breakdown.get("capital_gains_tax")),
            # The return has to state surcharge and marginal relief as their
            # own lines; a total that silently includes them cannot be
            # reconciled by anyone checking the computation.
            "Surcharge": _num(breakdown.get("surcharge")),
            "SurchargeRate": _num(breakdown.get("surcharge_rate")),
            "MarginalRelief": _num(breakdown.get("marginal_relief")),
            "HealthAndEducationCess": _num(breakdown.get("cess")),
            "TotalTaxLiability": _num(breakdown.get("total_tax_liability")),
        },
        "TaxesPaid": {
            "TDSOnSalary": _num(breakdown.get("tds_already_paid")),
            "AdvanceTax": _num(breakdown.get("advance_tax_paid")),
            "SelfAssessmentTax": _num(form26as.get("self_assessment_tax_paid")),
            "TotalTaxesPaid": _num(breakdown.get("tds_already_paid"))
                              + _num(breakdown.get("advance_tax_paid")),
        },
        "RefundOrPayable": {
            "NetTaxPayable": round(max(0.0, net_payable), 2),
            "RefundDue": round(abs(min(0.0, net_payable)), 2),
            "Status": "PAYABLE" if net_payable > 0 else ("REFUND" if net_payable < 0 else "NIL"),
        },
    }

    audit.append(
        "n12_generate_json: ITR payload built for {} under the {} regime, status {}".format(
            state.get("itr_form_type"), payload["FilingInformation"]["TaxRegimeOpted"],
            payload["RefundOrPayable"]["Status"],
        )
    )

    return {
        "itr_json_payload": payload,
        "audit_trail": audit,
        "current_phase": "json_generated",
    }
