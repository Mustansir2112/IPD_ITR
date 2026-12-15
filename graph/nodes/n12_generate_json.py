from tax.policies import for_state
from graph.state import ITRState
from tax.capital_gains import normalise_capital_gains
from tax.money import optional_amount


def _num(value) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return round(float(value), 2)
    return 0.0


DEDUCTION_FIELDS = {
    "Section80C": "investments", "Section80CCD1B": "additional_nps",
    "Section80CCD2": "employer_nps", "Section80D_SelfFamily": "health_insurance",
    "Section80D_Parents": "parents_health_insurance", "Section80G_Donations": "donations",
    "Section80E_EducationLoanInterest": "education", "Section80TTA": "savings",
    "Section80TTB": "deposits", "TotalChapterVIA": "total",
}


def generate_json(state: ITRState) -> dict:
    audit = list(state.get("audit_trail") or [])

    breakdown = state.get("final_tax_breakdown") or {}
    form16 = state.get("form16_partb") or {}
    capital_gains = normalise_capital_gains(state.get("capital_gains") or {})
    parta = state.get("form16_parta") or {}
    form26as = state.get("form26as") or {}

    regime = state.get("user_chosen_regime") or state.get("recommended_regime") or "new"
    is_old = regime == "old"

    chapter = breakdown.get("chapter_via") or {}
    deductions_via = {
        "Section80C": _num(chapter.get("total_80c")),
        "Section80CCD1B": _num(chapter.get("nps_additional")),
        "Section80CCD2": _num(chapter.get("employer_nps") if is_old else breakdown.get("employer_nps")),
        "Section80D_SelfFamily": _num(chapter.get("health_insurance_self")),
        "Section80D_Parents": _num(chapter.get("health_insurance_parents")),
        "Section80G_Donations": _num(chapter.get("donations_80g")),
        "Section80E_EducationLoanInterest": _num(chapter.get("education_loan_interest")),
        "Section80TTB" if chapter.get("interest_section") == "80TTB" else "Section80TTA":
            _num(chapter.get("interest_deduction")),
    }
    housing = _num(chapter.get("home_loan_interest"))
    deductions_via["TotalChapterVIA"] = max(0.0, _num(breakdown.get("total_deductions")) - housing)
    net_payable = _num(breakdown.get("net_payable_or_refund"))

    policy = for_state(state)
    payload: dict = {
        "SchemaVersion": policy.metadata()["schema_version"],
        "TaxPolicy": policy.metadata(),
        "OfficialFilingSchema": False,
        "Warnings": state.get("validation_flags", []),
        "Excluded": ["Interest and late fees", "Filing and payment"],
        "Comparison": {name: state.get(name) for name in ("old_regime", "new_regime")},
        "Recommendation": {"regime": state.get("recommended_regime"), "reason": state.get("recommendation_reason")},
        "RuleSources": state.get("rule_sources", []),
        "ArtifactType": "Draft tax computation",
        "FilingInformation": {
            "Resident": state.get("resident", True),
            "AgeGroup": breakdown.get("age_bracket"),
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
            "LeaveTravelExemption": _num(breakdown.get("lta_exemption")),
            "GrossSalary": _num(breakdown.get("gross_salary")),
            "BasicSalary": _num(optional_amount(form16.get("basic_salary"))),
            "HRAReceived": _num(optional_amount(form16.get("hra_received"))),
            "HRAExemptionSection10_13A": _num(breakdown.get("hra_exemption")),
            "StandardDeductionSection16ia": _num(breakdown.get("standard_deduction")),
            "ProfessionalTaxSection16iii": _num(breakdown.get("professional_tax")),
            "IncomeFromSalary": _num(breakdown.get("salary_income")),
            "BusinessIncome": breakdown.get("business_income"),
            "Section24b_HomeLoanInterest": housing,
            "IncomeFromOtherSources": _num(breakdown.get("other_income")),
            "GrossTotalIncome": _num(breakdown.get("gross_total_income"))
                                + _num(breakdown.get("special_rate_income")),
        },
        # Schedule CG has to state the two halves of FY 2024-25 separately:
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
            "SlabBreakdown": breakdown.get("slab_breakdown"),
            "Rebate": _num(breakdown.get("rebate")),
            "RebateMarginalRelief": _num(breakdown.get("rebate_relief")),
            "SurchargeMarginalRelief": _num(breakdown.get("surcharge_relief")),
            "SpecialRates": breakdown.get("capital_gains_breakdown"),
            "TotalIncome": _num(breakdown.get("total_income_including_gains")),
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
            "TDSOnSalary": _num(breakdown.get("salary_tds")),
            "TDSOther": _num(breakdown.get("other_tds")),
            "AdvanceTax": _num(optional_amount(form26as.get("advance_tax_paid"))),
            "SelfAssessmentTax": _num(optional_amount(form26as.get("self_assessment_tax_paid"))),
            "TCS": _num(breakdown.get("tcs")),
            "TotalTaxesPaid": _num(breakdown.get("tcs")) + _num(breakdown.get("tds_already_paid"))
                              + _num(breakdown.get("advance_tax_paid")),
        },
        "RefundOrPayable": {
            "NetTaxPayable": round(max(0.0, net_payable), 2),
            "RefundDue": round(abs(min(0.0, net_payable)), 2),
            "Status": "PAYABLE" if net_payable > 0 else ("REFUND" if net_payable < 0 else "NIL"),
        },
    }

    if policy.split_gains and not breakdown.get("tcs"):
        payload["TaxesPaid"].pop("TCS")  # Preserve the v1 historical credit shape when absent.
    if not policy.split_gains:
        payload["ScheduleCapitalGains"] = {"Amounts": capital_gains, "Calculation": breakdown.get("capital_gains_breakdown")}
    if not policy.assessment:
        filing = payload["FilingInformation"]
        filing["TaxYear"] = filing.pop("FinancialYear")
        filing.pop("AssessmentYear")
        filing["IllustrativeFormOnly"] = filing.pop("ITRFormType")
        payload["Deductions"] = {DEDUCTION_FIELDS[key]: amount for key, amount in payload.pop("DeductionsVI_A").items()}
        payload["TaxComputation"].pop("RebateSection87A")
        income = payload["IncomeDetails"]
        for field, name in (("HRAExemptionSection10_13A", "HRAExemption"),
                            ("StandardDeductionSection16ia", "StandardDeduction"),
                            ("ProfessionalTaxSection16iii", "ProfessionalTax"),
                            ("Section24b_HomeLoanInterest", "HousingInterest")):
            income[name] = income.pop(field)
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
