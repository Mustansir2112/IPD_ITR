import json
from pathlib import Path
from xml.sax.saxutils import escape

from agents.models import (
    gemini_flash,
    gemini_pro,
    groq_large,
    invoke_with_retry,
    response_text,
)
from config import settings
from graph.state import ITRState

XAI_PROMPT = """Explain to an Indian taxpayer, in plain language they can understand \
without any tax knowledge, why their final tax for FY 2024-25 came out the way it did.

Write 3 short paragraphs, no headings, no bullet points, under 220 words total:
1. State the total income including any special-rate gains and the final tax liability.
Describe only the liability here. The payment and refund calculation is printed separately.
2. Describe only the deductions actually applied. Zero claimed does not mean zero invested.
3. State which regime the user chose. They may have chosen the higher liability.

Every figure below is already correct. Quote them exactly and never compute a new one.

{facts}
"""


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
    lines = [
        f"Regime chosen: {state.get('user_chosen_regime')}",
        f"ITR form: {state.get('itr_form_type')}",
        f"Ordinary income before deductions: {_rupees(breakdown.get('gross_total_income'))}",
        f"Total deductions applied: {_rupees(breakdown.get('total_deductions'))}",
        f"Income taxed at slab rates: {_rupees(breakdown.get('taxable_income'))}",
        f"Total income including gains: {_rupees(breakdown.get('total_income_including_gains'))}",
        f"Capital gains tax: {_rupees(breakdown.get('capital_gains_tax'))}",
        f"Tax before rebate: {_rupees(breakdown.get('tax_on_income'))}",
        f"Section 87A rebate: {_rupees(breakdown.get('rebate_87a'))}",
        f"Surcharge: {_rupees(breakdown.get('surcharge'))}",
        f"Health and education cess: {_rupees(breakdown.get('cess'))}",
        f"Total tax liability: {_rupees(breakdown.get('total_tax_liability'))}",
        f"80C claimed: {_rupees(profile.get('total_80c'))}",
        f"80G deduction claimed: {_rupees(profile.get('donations_80g'))}",
        f"NPS 80CCD(1B): {_rupees(profile.get('nps_additional'))}",
        f"HRA exemption: {_rupees(profile.get('hra_exemption_calculated'))}",
        f"Health insurance 80D: {_rupees(_num(profile.get('health_insurance_self')) + _num(profile.get('health_insurance_parents')))}",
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
            f"in advance and self-assessment tax. After credits and rounding, "
            f"the draft shows {position}.")


def _generate_explanation(state: ITRState) -> tuple[str, list[str]]:
    """Gemini Pro writes best, but every Pro-tier model returns 429 almost
    immediately on the free tier and even Flash is capped at a few requests a
    day. Each fallback keeps the taxpayer's return alive rather than failing it
    over a quota; Groq is last because its prose is the least polished."""
    prompt = XAI_PROMPT.format(
        regime=state.get("user_chosen_regime") or "chosen", facts=_facts(state)
    )
    notes = []
    for model, name in (
        (gemini_pro, "gemini pro"),
        (gemini_flash, "gemini flash"),
        (groq_large, "groq"),
    ):
        try:
            text = response_text(invoke_with_retry(model, prompt, max_attempts=2)).strip()
            if text:
                notes.append(f"n14_generate_outputs: explanation written by {name}")
                return text, notes
        except Exception as e:
            notes.append(f"n14_generate_outputs: {name} unavailable ({type(e).__name__})")
    return "", notes


def _build_pdf(path: Path, state: ITRState, explanation: str) -> None:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
    )

    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["Normal"], fontSize=9, leading=13, alignment=TA_LEFT)
    h1 = ParagraphStyle("h1", parent=styles["Heading1"], fontSize=15, spaceAfter=8)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=11, spaceBefore=10, spaceAfter=5)

    def table(rows, widths=(95 * mm, 65 * mm)):
        t = Table(rows, colWidths=list(widths), hAlign="LEFT")
        t.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B0B7C3")),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8ECF3")),
            ("ALIGN", (1, 0), (1, -1), "RIGHT"),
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

    # Page 1 -- taxpayer and filing information
    story.append(Paragraph("Draft Tax Computation", h1))
    story.append(Paragraph(
        f"Assessment Year {state.get('assessment_year')} &nbsp;|&nbsp; "
        f"Financial Year {state.get('financial_year')}", body))
    story.append(Spacer(1, 8))
    story.append(table([
        ["Field", "Value"],
        ["PAN", state.get("user_pan") or "not available"],
        ["ITR form", state.get("itr_form_type") or "not determined"],
        ["Taxpayer type", state.get("taxpayer_type") or "salaried"],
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
        ["Advance and self-assessment tax", _rupees(breakdown.get("advance_tax_paid"))],
        ["Taxes already paid", _rupees(_num(breakdown.get("tds_already_paid")) + _num(breakdown.get("advance_tax_paid")))],
        ["Amount payable" if net > 0 else "Refund due" if net < 0 else "Nil balance", _rupees(abs(net))],
    ]))

    # Page 2 -- income and deductions
    story.append(PageBreak())
    story.append(Paragraph("Income and Deductions", h1))
    story.append(table([
        ["Income", "Amount"],
        ["Ordinary income before deductions", _rupees(breakdown.get("gross_total_income"))],
        ["Total deductions", "(" + _rupees(breakdown.get("total_deductions")) + ")"],
        ["Income taxed at slab rates", _rupees(breakdown.get("taxable_income"))],
        ["Total income including gains", _rupees(breakdown.get("total_income_including_gains"))],
    ] + ([
        ["Surcharge at {:.0%}".format(breakdown.get("surcharge_rate") or 0),
         _rupees(breakdown.get("surcharge_before_relief"))],
    ] if (breakdown.get("surcharge_before_relief") or 0) > 0 else []) + ([
        ["Less: marginal relief", "(" + _rupees(breakdown.get("marginal_relief")) + ")"],
    ] if (breakdown.get("marginal_relief") or 0) > 0 else [])))
    story.append(Spacer(1, 10))
    story.append(Paragraph("Deductions claimed", h2))
    story.append(table([
        ["Section", "Amount"],
        ["Employer NPS (80CCD(2))", _rupees(breakdown.get("employer_nps") or profile.get("employer_nps"))],
        ["80C investments", _rupees(profile.get("total_80c"))],
        ["80CCD(1B) NPS", _rupees(profile.get("nps_additional"))],
        ["80D health insurance (self)", _rupees(profile.get("health_insurance_self"))],
        ["80D health insurance (parents)", _rupees(profile.get("health_insurance_parents"))],
        ["HRA exemption", _rupees(breakdown.get("hra_exemption"))],
        ["24(b) home loan interest", _rupees(profile.get("home_loan_interest"))],
        ["80G donations", _rupees(profile.get("donations_80g"))],
    ]))

    # Page 3 -- regime comparison
    story.append(PageBreak())
    story.append(Paragraph("Tax Computation", h1))
    chosen = (state.get("user_chosen_regime") or "").upper()
    story.append(Paragraph(f"Computed under the <b>{chosen}</b> regime.", body))
    story.append(Spacer(1, 8))
    story.append(table([
        ["Line", "Old regime", "New regime"],
        ["Ordinary income before deductions", _rupees(old_regime.get("gross_total_income")), _rupees(new_regime.get("gross_total_income"))],
        ["Total deductions", _rupees(old_regime.get("total_deductions")), _rupees(new_regime.get("total_deductions"))],
        ["Income taxed at slab rates", _rupees(old_regime.get("taxable_income")), _rupees(new_regime.get("taxable_income"))],
        ["Total income including gains", _rupees(old_regime.get("total_income_including_gains")), _rupees(new_regime.get("total_income_including_gains"))],
        ["Capital gains tax", _rupees(old_regime.get("capital_gains_tax")), _rupees(new_regime.get("capital_gains_tax"))],
        ["Tax on income", _rupees(old_regime.get("tax_on_income")), _rupees(new_regime.get("tax_on_income"))],
        ["Section 87A rebate", _rupees(old_regime.get("rebate_87a")), _rupees(new_regime.get("rebate_87a"))],
        ["Surcharge", _rupees(old_regime.get("surcharge")), _rupees(new_regime.get("surcharge"))],
        ["Cess", _rupees(old_regime.get("cess")), _rupees(new_regime.get("cess"))],
        ["Total tax liability", _rupees(old_regime.get("total_tax_liability")), _rupees(new_regime.get("total_tax_liability"))],
    ], widths=(70 * mm, 45 * mm, 45 * mm)))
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
        story.append(Paragraph("All validation checks passed with no issues.", body))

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

    if state.get("demo_mode") or settings.APP_MODE == "team":
        explanation, notes = _facts(state), ["Explanation rendered from computed figures."]
    else:
        explanation, notes = _generate_explanation(state)
    audit.extend(notes)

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
