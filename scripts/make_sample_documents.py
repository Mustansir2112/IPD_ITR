"""Generates the sample PDFs used by the demo buttons and the scenario tests.

Run: python scripts/make_sample_documents.py

Written as real text (not scanned images) so pdfplumber reads them natively and
a demo does not depend on EasyOCR being warm. Figures match the expectations
asserted in tests/scenarios/, so changing a number here breaks a test rather
than quietly changing what the demo proves.
"""

from pathlib import Path
import re

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

OUT_DIR = Path(__file__).parent.parent / "frontend" / "public" / "samples"


def write_pdf(name: str, lines: list[str]) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / name
    pdf = canvas.Canvas(str(path), pagesize=A4, invariant=1)
    _, height = A4
    y = height - 20 * mm
    for line in lines:
        if y < 20 * mm:
            pdf.showPage()
            y = height - 20 * mm
        pdf.setFont("Helvetica-Bold" if line.isupper() and line.strip() else "Helvetica", 9)
        pdf.drawString(18 * mm, y, line)
        y -= 5 * mm
    pdf.save()
    return path


# ---------------------------------------------------------------- salaried --

FORM16 = [
    "FORM NO. 16",
    "PART A",
    "Certificate under section 203 of the Income-tax Act, 1961",
    "",
    "Name and address of the Employer: Northwind Systems Private Limited",
    "TAN of Deductor: MUMN12345A      PAN of Deductor: AABCN1234M",
    "Name and address of the Employee: Priya Sharma, 14 Linking Road, Mumbai",
    "PAN of Employee: ABCPS1234F",
    "Assessment Year: 2025-26        Period: 01-04-2024 to 31-03-2025",
    "",
    "Summary of amount paid / credited and tax deducted at source",
    "Quarterly Statements of TDS",
    "Quarter   Amount paid/credited    Tax deposited",
    "Q1              3,75,000              27,500",
    "Q2              3,75,000              27,500",
    "Q3              3,75,000              27,500",
    "Q4              3,75,000              27,500",
    "Total           15,00,000            1,10,000",
    "",
    "PART B",
    "Details of Salary Paid and any other income and tax deducted",
    "",
    "1. Gross Salary",
    "   (a) Salary as per provisions contained in section 17(1)      15,00,000",
    "   (b) Value of perquisites under section 17(2)                         0",
    "   Total                                                        15,00,000",
    "   Basic Salary                                                  7,50,000",
    "   House Rent Allowance                                          3,00,000",
    "",
    "2. Less: Allowances to the extent exempt under section 10",
    "   House Rent Allowance under section 10(13A)                            0",
    "",
    "4. Less: Deductions under section 16",
    "   (ia) Standard deduction                                          50,000",
    "   (iii) Tax on employment / Professional tax                        2,400",
    "",
    "6. Deductions under Chapter VI-A",
    "   (a) Deduction in respect of life insurance, provident fund etc.",
    "       under section 80C                                         1,50,000",
    "   (b) Deduction in respect of health insurance under section 80D        0",
    "",
    "Tax deducted as per Form 16                                     1,10,000",
]

FORM26AS = [
    "FORM 26AS",
    "Annual Tax Statement under Section 203AA",
    "",
    "Permanent Account Number (PAN): ABCPS1234F",
    "Name of Assessee: PRIYA SHARMA",
    "Assessment Year: 2025-26     Financial Year: 2024-25",
    "",
    "PART A - Details of Tax Deducted at Source",
    "Name of Deductor: Northwind Systems Private Limited",
    "TAN of Deductor: MUMN12345A",
    "Section: 192 (Salary)",
    "",
    "Quarter    Amount Paid/Credited    Tax Deducted    Tax Deposited",
    "Q1              3,75,000              27,500          27,500",
    "Q2              3,75,000              27,500          27,500",
    "Q3              3,75,000              27,500          27,500",
    "Q4              3,75,000              27,500          27,500",
    "Total TDS on Salary                                 1,10,000",
    "",
    "PART C - Details of Tax Paid (other than TDS or TCS)",
    "Advance Tax Paid                                           0",
    "Self Assessment Tax Paid                                   0",
]

# ---------------------------------------------------------------- business --

PL_STATEMENT = [
    "SRI VENKATESHWARA TRADERS",
    "Proprietor: Ramesh Kumar      PAN: AAAPK5678Q",
    "Nature of Business: Wholesale trading of electrical goods",
    "",
    "PROFIT AND LOSS ACCOUNT",
    "for the year ended 31 March 2025",
    "",
    "INCOME",
    "Revenue from operations (turnover)                       72,00,000",
    "   Received through banking / digital channels           68,00,000",
    "   Received in cash                                       4,00,000",
    "Other income                                                      0",
    "Total income                                             72,00,000",
    "",
    "EXPENDITURE",
    "Purchases                                                42,00,000",
    "Salaries and wages                                        5,60,000",
    "Rent paid                                                 3,60,000",
    "Depreciation                                                90,000",
    "Interest paid                                               70,000",
    "Other expenses                                            1,20,000",
    "Total expenses                                           54,00,000",
    "",
    "Gross profit                                             30,00,000",
    "Net profit for the year                                  18,00,000",
]

BANK_STATEMENT = [
    "UNION BANK OF INDIA",
    "STATEMENT OF ACCOUNT",
    "",
    "Account Name: SRI VENKATESHWARA TRADERS",
    "Account Number: 3920100xxxxxx41      IFSC: UBIN0539201",
    "Statement Period: 01-04-2024 to 31-03-2025",
    "",
    "Transaction Date   Narration                    Deposit      Withdrawal",
    "15-04-2024         UPI collections              5,80,000              0",
    "15-05-2024         UPI collections              5,40,000              0",
    "16-06-2024         NEFT customer receipts       6,10,000              0",
    "15-07-2024         UPI collections              5,70,000              0",
    "16-08-2024         NEFT customer receipts       5,20,000              0",
    "15-09-2024         UPI collections              5,90,000              0",
    "15-10-2024         Festive season receipts      7,40,000              0",
    "16-11-2024         UPI collections              5,30,000              0",
    "15-12-2024         NEFT customer receipts       5,60,000              0",
    "15-01-2025         UPI collections              5,10,000              0",
    "15-02-2025         UPI collections              5,20,000              0",
    "15-03-2025         Year end receipts            5,30,000              0",
    "",
    "Opening balance                                            2,10,000",
    "Closing balance                                            4,85,000",
]

SAMPLES = {
    "salaried_form16.pdf": FORM16,
    "salaried_form26as.pdf": FORM26AS,
    "mismatch_form26as.pdf": [
        "CREDIT MISMATCH EXAMPLE",
        *(line.replace("27,500          27,500", "27,500          25,000")
          .replace("1,10,000", "1,00,000") for line in FORM26AS),
    ],
    "dated_equity_gains.pdf": [
        "CAPITAL GAINS STATEMENT", "Synthetic listed equity sale",
        "Account holder PAN: ABCPS1234F", "FY 2024-25",
        "Short term capital gain under section 111A on STT-paid listed equity",
        "Transfer date: 08 August 2024", "Acquisition date: 11 June 2024",
        "Sale consideration: 2,00,000", "Acquisition cost: 1,00,000",
        "Short term capital gain: 1,00,000", "No other gains or losses.",
    ],
    "correction_form16.pdf": ["EXTRACTION REVIEW EXAMPLE", *FORM16],
    "business_profit_loss.pdf": PL_STATEMENT,
    "professional_profit_loss.pdf": [
        "MEDICAL PRACTICE", "Proprietor PAN: ABCPS1234F", "PROFIT AND LOSS ACCOUNT",
        "for the year ended 31 March 2025", "Gross receipts from medical services: 40,00,000",
        "Digital receipts: 40,00,000", "Cash receipts: 0", "Total expenses: 16,00,000",
        "Net profit for the year: 24,00,000",
    ],
    "business_bank_statement.pdf": BANK_STATEMENT,
}


def business_period_samples() -> dict[str, list[str]]:
    """Business examples whose printed dates agree with each selectable policy."""
    result = {}
    for start, key in ((2024, "FY2024-25"), (2025, "FY2025-26"), (2026, "TY2026-27")):
        end = start + 1
        period = f"{start}-{str(end)[-2:]}"
        if key.startswith("FY"):
            heading = f"Financial Year: {period}    Assessment Year: {end}-{str(end + 1)[-2:]}"
        else:
            heading = f"Tax Year: {period}"

        def shift_years(line: str) -> str:
            return re.sub(r"2024|2025", lambda match: str(int(match.group()) + start - 2024), line)

        pl = [shift_years(line) for line in PL_STATEMENT]
        pl.insert(6, heading)
        bank = [shift_years(line) for line in BANK_STATEMENT]
        bank.insert(5, heading)
        suffix = str(start)
        result[f"business_profit_loss_{suffix}.pdf"] = pl
        result[f"business_bank_statement_{suffix}.pdf"] = bank
    return result


def main() -> None:
    for name, lines in {**SAMPLES, **business_period_samples()}.items():
        print(f"wrote {write_pdf(name, lines)}")


if __name__ == "__main__":
    main()
