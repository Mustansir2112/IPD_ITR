"""Synthetic provider responses for the bundled and byte-verified example PDFs."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

SAMPLES = Path(__file__).resolve().parents[1] / "frontend" / "public" / "samples"


@lru_cache
def sample_digests():
    names = ("salaried_form16.pdf", "salaried_form26as.pdf", "correction_form16.pdf",
             "business_profit_loss.pdf", "business_bank_statement.pdf", "professional_profit_loss.pdf",
             "dated_equity_gains.pdf", "mismatch_form26as.pdf")
    names += tuple(f"business_{kind}_{year}.pdf" for kind in ("profit_loss", "bank_statement")
                   for year in (2024, 2025, 2026))
    names += tuple(f"{kind}_{year}.pdf" for kind in ("salary", "credits") for year in (2024, 2025, 2026))
    return {sha256((SAMPLES / name).read_bytes()).digest() for name in names}


def extracted_fields(text: str, template: Path) -> dict:
    salary_pan = "ABCPS1234F"
    fields = {
        "form16a": {"employee_pan": salary_pan, "total_amount_paid": 1500000, "tds_total": 110000},
        "form16b": {"employee_pan": salary_pan, "gross_salary": 1500000, "basic_salary": 750000,
                    "hra_received": 300000, "professional_tax": 2400, "deduction_80c": 150000,
                    "tds_as_per_form16": 110000},
        "form26as": {"pan": salary_pan, "total_tds_salary": 110000, "advance_tax_paid": 0,
                     "self_assessment_tax_paid": 0},
        "itr3_pl": {"proprietor_pan": "AAAPK5678Q", "business_type": "trader",
                    "gross_receipts": 7200000, "digital_receipts": 6800000,
                    "cash_receipts": 400000, "net_profit": 1800000},
        "capital_gains": {"equity_stcg_from_23jul": 100000},
        "bank_statement": {"total_credits": 7200000},
    }
    if template.stem in ("form130_salary", "form168", "form130_tds", "gains_annual") or "Gross salary:" in text or "TDS on salary:" in text and "Taxpayer PAN:" in text:
        from ocr.documents import labelled_fields
        import json
        return labelled_fields(text, json.loads(template.read_text(encoding="utf8")))[0]
    data = fields[template.stem]
    if template.stem == "form26as" and "CREDIT MISMATCH EXAMPLE" in text:
        data["total_tds_salary"] = 100000
    if template.stem == "itr3_pl" and "MEDICAL PRACTICE" in text:
        return {"proprietor_pan": salary_pan, "business_type": "medical",
                "gross_receipts": 4000000, "cash_receipts": 0, "digital_receipts": 4000000,
                "net_profit": 2400000}
    if template.stem == "form16b" and "EXTRACTION REVIEW EXAMPLE" in text:
        data["gross_salary"] = None
    return data
