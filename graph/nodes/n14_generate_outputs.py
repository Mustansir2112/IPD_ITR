import json
from pathlib import Path
from xml.sax.saxutils import escape

from tax.policies import SOURCES, for_state
from config import settings
from graph.state import ITRState

def _num(value) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return 0.0


def _rupees(value) -> str:
    """Indian digit grouping: 8,00,000 rather than 800,000."""
    value = _num(value)
    negative = value < 0
    whole = f"{abs(value):.0f}"
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        whole = ",".join(parts) + "," + tail
    return ("-" if negative else "") + "Rs " + whole


def _facts(state: ITRState) -> str:
    breakdown = state.get("final_tax_breakdown") or {}
    profile = breakdown.get("chapter_via") or {}
    sections = for_state(state).sections
    lines = [
        f"Regime chosen: {state.get('user_chosen_regime')}",
        f"Illustrative form: {state.get('itr_form_type')}",
        f"Gross salary: {_rupees(breakdown.get('gross_salary'))}",
        f"Standard deduction already applied: {_rupees(breakdown.get('standard_deduction'))}",
        f"Professional tax deducted: {_rupees(breakdown.get('professional_tax'))}",
        f"Ordinary income after salary adjustments: {_rupees(breakdown.get('gross_total_income'))}",
        f"Further deductions: {_rupees(breakdown.get('total_deductions'))}",
        f"Income taxed at slab rates: {_rupees(breakdown.get('taxable_income'))}",
        f"Total income including gains: {_rupees(breakdown.get('total_income_including_gains'))}",
        f"Capital gains tax: {_rupees(breakdown.get('capital_gains_tax'))}",
        f"Tax before rebate: {_rupees(breakdown.get('tax_on_income'))}",
        f"Section {sections['rebate']} rebate and relief: {_rupees(breakdown.get('rebate_87a'))}",
        f"Surcharge: {_rupees(breakdown.get('surcharge'))}",
        f"Health and education cess: {_rupees(breakdown.get('cess'))}",
        f"Total tax liability: {_rupees(breakdown.get('total_tax_liability'))}",
        f"Investments claimed: {_rupees(profile.get('total_80c'))}",
        f"Eligible donations: {_rupees(profile.get('donations_80g'))}",
        f"Additional NPS: {_rupees(profile.get('nps_additional'))}",
        f"HRA exemption: {_rupees(breakdown.get('hra_exemption'))}",
        f"Health insurance: {_rupees(_num(profile.get('health_insurance_self')) + _num(profile.get('health_insurance_parents')))}",
    ]
    return "\n".join(lines)


def _payment_summary(breakdown: dict) -> str:
    net = _num(breakdown.get("net_payable_or_refund"))
    tds = _num(breakdown.get("tds_already_paid"))
    other = _num(breakdown.get("advance_tax_paid"))
    position = (f"{_rupees(net)} payable" if net > 0 else
                f"a refund of {_rupees(-net)}" if net < 0 else "a nil balance")
    return (f"Tax liability is {_rupees(breakdown.get('total_tax_liability'))}. "
            f"Your payments include {_rupees(tds)} in TDS and {_rupees(other)} "
            f"in advance and self-assessment tax, plus {_rupees(breakdown.get('tcs'))} in TCS. "
            f"After credits and rounding, "
            f"the draft shows {position}.")


def _build_pdf(path: Path, state: ITRState, explanation: str) -> None:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
    )

    policy = for_state(state)
    sections = policy.sections
    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["Normal"], fontSize=9, leading=13, alignment=TA_LEFT)
    h1 = ParagraphStyle("h1", parent=styles["Heading1"], fontSize=15, spaceAfter=8)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=11, spaceBefore=10, spaceAfter=5)

    def table(rows, widths=(95 * mm, 65 * mm)):
        t = Table(rows, repeatRows=1, colWidths=list(widths), hAlign="LEFT")
        t.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B0B7C3")),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8ECF3")),
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ]))
        return t

    breakdown = state.get("final_tax_breakdown") or {}
    old_regime = state.get("old_regime") or {}
    new_regime = state.get("new_regime") or {}
    profile = breakdown.get("chapter_via") or {}
    net = _num(breakdown.get("net_payable_or_refund"))

    # Annotated because reportlab ships no type stubs: without it the checker
    # infers list[Paragraph] from the first append and rejects every Spacer,
    # Table and PageBreak that follows.
    story: list = []

    def income_rows(*regimes):
        rows = []
        if any(r.get("gross_salary") for r in regimes):
            for label, key in (
                ("Gross salary", "gross_salary"),
                ("Less HRA exemption", "hra_exemption"),
                ("Less LTA exemption", "lta_exemption"),
                (f"Less standard deduction ({sections['standard_deduction']})", "standard_deduction"),
                ("Less professional tax", "professional_tax"),
                ("Income from salary", "salary_income"),
            ):
                rows.append([label, *(_rupees(r.get(key)) for r in regimes)])
        for label, key in (
            ("Business income", "business_income"),
            ("Other income", "other_income"),
            ("Slab-rated gains", "slab_gains"),
            ("Ordinary income", "gross_total_income"),
            ("Special-rate income", "special_rate_income"),
            ("Gross total including gains", "total_gross_income"),
            ("Less further deductions", "total_deductions"),
            ("Income taxed at slab rates", "taxable_income"),
            ("Total income including gains", "total_income_including_gains"),
        ):
            if key in {"business_income", "other_income", "special_rate_income", "slab_gains"} and not any(r.get(key) for r in regimes):
                continue
            rows.append([label, *(_rupees(r.get(key)) for r in regimes)])
        return rows

    def balance(regime):
        value = _num(regime.get("net_payable_or_refund"))
        return ("Pay " if value > 0 else "Refund " if value < 0 else "") + _rupees(abs(value))

    # Page 1 -- taxpayer and filing information
    story.append(Paragraph("Draft Tax Computation", h1))
    story.append(Paragraph(
        f"{policy.label} | {policy.law} | Simulation only", body))
    story.append(Paragraph("Interest and filing fees are outside this estimate. This is not a filing form.", body))
    story.append(Spacer(1, 8))
    story.append(table([
        ["Field", "Value"],
        ["PAN", state.get("user_pan") or "not available"],
        ["Illustrative form", state.get("itr_form_type") or "not determined"],
        ["Taxpayer type", state.get("taxpayer_type") or "salaried"],
        ["Residence", "Resident" if state.get("resident", True) else "Non-resident"],
        ["Age group", str(breakdown.get("age_bracket") or "unspecified").replace("_", " ")],
        ["Recommended regime", state.get("recommended_regime") or "-"],
        ["Selected regime", (state.get("user_chosen_regime") or "").upper() or "not chosen"],
        ["Identity verified", "Yes" if state.get("identity_verified") else "No"],
        ["Session", state.get("session_id") or ""],
    ]))
    story.append(Spacer(1, 10))
    story.append(Paragraph("Final position", h2))
    story.append(table([
        ["Description", "Amount"],
        ["Total tax liability", _rupees(breakdown.get("total_tax_liability"))],
        ["TDS", _rupees(breakdown.get("tds_already_paid"))],
        ["TCS", _rupees(breakdown.get("tcs"))],
        ["Advance tax", _rupees(breakdown.get("advance_only"))],
        ["Self-assessment tax", _rupees(breakdown.get("self_assessment_tax"))],
        ["Taxes already paid", _rupees(breakdown.get("total_paid"))],
        ["Amount payable" if net > 0 else "Refund due" if net < 0 else "Nil balance", _rupees(abs(net))],
    ]))

    # Page 2 -- income and deductions
    story.append(PageBreak())
    story.append(Paragraph("Income and Deductions", h1))
    story.append(table([
        ["Income", "Amount"],
        *income_rows(breakdown),
    ] + ([
        ["Surcharge at {:.0%}".format(breakdown.get("surcharge_rate") or 0),
         _rupees(breakdown.get("surcharge_before_relief"))],
    ] if (breakdown.get("surcharge_before_relief") or 0) > 0 else []) + ([
        ["Less: marginal relief", "(" + _rupees(breakdown.get("marginal_relief")) + ")"],
    ] if (breakdown.get("marginal_relief") or 0) > 0 else [])))
    story.append(Spacer(1, 10))
    story.append(Paragraph("Further deductions", h2))
    story.append(table([
        ["Section", "Amount"],
        [f"Employer NPS ({sections['employer_nps']})", _rupees(breakdown.get("employer_nps") or profile.get("employer_nps"))],
        [f"{sections['investments']} investments", _rupees(profile.get("total_80c"))],
        ["Employee NPS included above", _rupees(profile.get("employee_nps"))],
        [f"{sections['additional_nps']} NPS", _rupees(profile.get("nps_additional"))],
        [f"{sections['health_insurance']} health insurance (self)", _rupees(profile.get("health_insurance_self"))],
        [f"{sections['health_insurance']} health insurance (parents)", _rupees(profile.get("health_insurance_parents"))],
        [f"{sections['education']} education loan interest", _rupees(profile.get("education_loan_interest"))],
        ["Savings and deposit interest", _rupees(profile.get("interest_deduction"))],
        [f"{sections['housing']} home loan interest", _rupees(profile.get("home_loan_interest"))],
        [f"{sections['donations']} donations", _rupees(profile.get("donations_80g"))],
    ]))

    gains = breakdown.get("capital_gains_breakdown") or {}
    if gains.get("total_gains"):
        story.append(Paragraph("Special-rate tax before rebate", h2))
        story.append(table([["Category", "Tax"]] + [
            [title, _rupees(gains.get(field))] for title, field in (
                (f"Equity short term ({sections['equity_stcg']})", "equity_stcg_tax"),
                (f"Equity long term ({sections['equity_ltcg']})", "equity_ltcg_tax"),
                (f"Property long term ({sections['property_ltcg']})", "property_ltcg_tax"),
                ("Debt long term", "debt_ltcg_tax"))]))
        story.append(Paragraph("Equity exemption used " + _rupees(gains.get("section_112a_exemption_used"))
                               + ". Unused basic exemption applied " + _rupees(gains.get("basic_exemption_used")), body))

    # Page 3 -- regime comparison
    story.append(PageBreak())
    story.append(Paragraph("Tax Computation", h1))
    chosen = (state.get("user_chosen_regime") or "").upper()
    story.append(Paragraph(
        f"{policy.label} | {policy.law} "
        f"&nbsp; | &nbsp; Selected regime <b>{chosen}</b>", body))
    story.append(Spacer(1, 8))
    widths = (70 * mm, 45 * mm, 45 * mm)
    comparison = [["Line", "Old regime", "New regime"], *income_rows(old_regime, new_regime)]
    for label, key in (
        ("Tax at slab rates", "tax_on_income"),
        (f"Less Section {sections['rebate']} rebate", "rebate"),
        ("Less rebate marginal relief", "rebate_relief"),
        ("Capital gains tax", "capital_gains_tax"),
        ("Surcharge before relief", "surcharge_before_relief"),
        ("Less surcharge marginal relief", "surcharge_relief"),
        ("Health and education cess (4%)", "cess"),
        ("Total tax liability", "total_tax_liability"),
        ("Less TCS", "tcs"),
        ("Less TDS", "tds_already_paid"),
        ("Less advance and self-assessment tax", "advance_tax_paid"),
    ):
        comparison.append([label, _rupees(old_regime.get(key)), _rupees(new_regime.get(key))])
    comparison.append(["Balance after rounding", balance(old_regime), balance(new_regime)])
    story.append(table(comparison, widths=widths))
    bands = breakdown.get("slab_breakdown") or []
    if bands:
        story.append(Paragraph(f"{chosen.title()} regime slab calculation", h2))
        story.append(table([
            ["Income in this band", "Rate", "Tax"],
            *[[_rupees(b["amount"]), f'{b["rate"]:.0%}', _rupees(b["tax"])] for b in bands],
            ["Tax before rebate and cess", "", _rupees(breakdown.get("tax_on_income"))],
        ], widths=widths))
    if state.get("recommendation_reason"):
        story.append(Spacer(1, 8))
        story.append(Paragraph("Why this regime", h2))
        story.append(Paragraph(state.get("recommendation_reason") or "", body))

    # Page 4 -- optimization suggestions
    story.append(PageBreak())
    story.append(Paragraph("Future Tax Planning", h1))
    accepted = set(state.get("user_accepted_suggestions") or [])
    suggestions = state.get("optimization_suggestions") or []
    if suggestions:
        rows = [["Section", "Unused", "Tax saved", "Accepted"]]
        for s in suggestions:
            rows.append([
                str(s.get("section")), _rupees(s.get("gap")),
                _rupees(s.get("additional_tax_saved")),
                "Yes" if str(s.get("section")) in accepted else "No",
            ])
        story.append(table(rows, widths=(38 * mm, 38 * mm, 38 * mm, 26 * mm)))
        story.append(Spacer(1, 8))
        for s in suggestions:
            story.append(Paragraph(f"<b>{escape(str(s.get('section')))}</b> - {escape(str(s.get('description','')))}", body))
            story.append(Spacer(1, 4))
    else:
        story.append(Paragraph("No unused deduction capacity was identified.", body))

    # Page 5 -- plain-English explanation and audit trail
    story.append(PageBreak())
    story.append(Paragraph("How This Was Calculated", h1))
    story.append(Paragraph(_payment_summary(breakdown), body))
    story.append(Spacer(1, 6))
    if explanation:
        for para in [p for p in explanation.split("\n") if p.strip()]:
            story.append(Paragraph(escape(para.strip()), body))
            story.append(Spacer(1, 6))
    else:
        story.append(Paragraph("A plain-language explanation could not be generated for this return.", body))
    story.append(Spacer(1, 8))
    story.append(Paragraph("Decision log", h2))
    for entry in state.get("audit_trail") or []:
        story.append(Paragraph("- " + escape(entry), body))

    # Page 6 -- validation flags
    story.append(PageBreak())
    story.append(Paragraph("Validation Checks", h1))
    story.append(Paragraph(f"{policy.label} | {policy.law} | {policy.metadata()['policy_id']}", body))
    story.append(Spacer(1, 8))
    flags = state.get("validation_flags") or []
    if flags:
        # Issue text is wrapped in a Paragraph so long messages wrap inside the
        # cell instead of overflowing the page.
        rows: list[list] = [["Severity", "Field", "Issue"]]
        for f in flags:
            rows.append([
                str(f.get("severity", "")).upper(), str(f.get("field", "")),
                Paragraph(escape(str(f.get("issue", ""))), body),
            ])
        story.append(table(rows, widths=(22 * mm, 40 * mm, 98 * mm)))
    else:
        story.append(Paragraph("No issues detected by the supported checks. Verify the draft before use.", body))

    story.append(Paragraph("Statutory references", h2))
    story.append(Paragraph(
        f"New regime section {sections['new_regime']}. Rebate section {sections['rebate']}. "
        f"Rounding section {sections['rounding']}.", body))
    for source in policy.sources:
        title = {"act": "Income-tax Act, 2025 as amended", "rules": "Income-tax Rules, 2026",
                 "finance": "Finance Act, 2026", "annual": "Form 168 guidance",
                 "transition": "Annual statement transition"}.get(source, "Income Tax Department rate table")
        story.append(Paragraph(f'<link href="{escape(SOURCES[source])}" color="#245A73">{title}</link>', body))

    if state.get("errors"):
        story.append(Spacer(1, 10))
        story.append(Paragraph("Some processing steps used a fallback. Review the validation checks.", body))

    SimpleDocTemplate(
        str(path), pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
        title=f"ITR Summary {state.get('session_id')}",
    ).build(story)


def generate_outputs(state: ITRState) -> dict:
    audit = list(state.get("audit_trail") or [])
    errors = list(state.get("errors") or [])
    session_id = state.get("session_id") or "session"

    if any(flag.get("severity") == "error" for flag in state.get("validation_flags") or []):
        return {"final_outputs_ready": False, "current_phase": "validation_blocked",
                "audit_trail": [*audit, "n14_generate_outputs: blocked by validation"]}
    previous_error_count = len(errors)
    output_dir = Path(settings.OUTPUT_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)

    explanation = _facts(state)
    audit.append("Explanation rendered from the selected policy and computed figures.")

    json_path = output_dir / f"{session_id}_ITR.json"
    try:
        json_path.write_text(
            json.dumps(state.get("itr_json_payload") or {}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        audit.append(f"n14_generate_outputs: wrote {json_path.name}")
    except Exception:
        errors.append("Could not write the draft computation.")
        audit.append(f"n14_generate_outputs: FAILED to write {json_path.name}")

    pdf_path = output_dir / f"{session_id}_Summary.pdf"
    try:
        # The audit trail passed to the PDF includes the entries added above.
        _build_pdf(pdf_path, {**state, "audit_trail": audit}, explanation)
        audit.append(f"n14_generate_outputs: wrote {pdf_path.name}")
    except Exception as e:
        errors.append("Could not write the summary PDF.")
        audit.append(f"n14_generate_outputs: FAILED to write {pdf_path.name} ({e})")

    breakdown = state.get("final_tax_breakdown") or {}
    payment_amount = max(0.0, _num(breakdown.get("net_payable_or_refund")))

    return {
        "final_outputs_ready": len(errors) == previous_error_count,
        "payment_amount": payment_amount,
        "errors": errors,
        "audit_trail": audit,
        "current_phase": "complete" if len(errors) == previous_error_count else "error",
    }
