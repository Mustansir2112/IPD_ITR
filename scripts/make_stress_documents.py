"""Generate reference documents for the FY 2024-25 live browser cases."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen.canvas import Canvas


DEST = Path(__file__).resolve().parents[1] / "output" / "pdf" / "high-value"
PERSON = "Mira Verma"
PAN = "ZZZPV4827Y"
EMPLOYER = "Blue Finch Research Pvt Ltd"


def money(value):
    digits = str(value)
    if len(digits) <= 3:
        return digits
    head, tail = digits[:-3], digits[-3:]
    while len(head) > 2:
        head, tail = head[:-2], head[-2:] + "," + tail
    return head + "," + tail


def document(name, title, subtitle, sections):
    DEST.mkdir(parents=True, exist_ok=True)
    page = Canvas(str(DEST / (name + ".pdf")), pagesize=A4, invariant=True)
    page.setTitle(title + " | Synthetic reference")
    width, height = A4

    def label(x, y, text, size=11, color="#18374D", bold=False, right=False):
        page.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        page.setFillColor(HexColor(color))
        (page.drawRightString if right else page.drawString)(x, y, text)

    page.setFillColor(HexColor("#12334A"))
    page.rect(0, height - 143, width, 143, fill=1, stroke=0)
    label(38, 802, "SYNTHETIC TEST DOCUMENT", 10, "#70DFCC", True)
    label(555, 802, "FY 2024-25    /    AY 2025-26", 10, "#FFFFFF", True, True)
    label(38, 760, title, 23, "#FFFFFF", True)
    label(38, 730, subtitle, 12, "#DBE9F1")
    y = 665
    for heading, rows in sections:
        label(38, y, heading.upper(), 10, "#086E69", True)
        y -= 11
        for i, (key, value) in enumerate(rows):
            if i % 2 == 0:
                page.setFillColor(HexColor("#EEF4F6"))
                page.rect(38, y - 27, 518, 27, fill=1, stroke=0)
            label(48, y - 18, key)
            label(
                546,
                y - 18,
                money(value) if isinstance(value, int) else value,
                bold=True,
                right=True,
            )
            y -= 27
        y -= 26
    assert y > 55, (name, y)
    page.setStrokeColor(HexColor("#AAC2CB"))
    page.line(38, 63, 556, 63)
    label(
        38,
        43,
        "Fictional records for software testing only. All amounts in Indian rupees.",
        9,
    )
    label(555, 43, "1 / 1", 9, right=True)
    page.save()


def salary(*, review=False, nil=False):
    gross = 5231290 if review else 5085000
    name = "salary-review" if review else "salary-nil" if nil else "salary-5085"
    document(
        name,
        "Form 16  /  Part B",
        "Annual salary statement   |   Section 17(1)",
        [
            (
                "Employment details",
                [
                    ("Employee name", PERSON),
                    ("Employee PAN", PAN),
                    ("Employer name", EMPLOYER),
                    ("Assessment year", "2025-26"),
                ],
            ),
            (
                "Salary for the year",
                [
                    ("Basic salary", 2500000),
                    ("House rent allowance received", 1000000),
                    ("Special allowance", gross - 3500000),
                    ("Gross salary under section 17(1)", gross),
                ],
            ),
            (
                "Deductions and withholding",
                [
                    ("HRA exemption", 0),
                    ("Standard deduction", 50000),
                    ("Professional tax paid", 2400),
                    ("Net taxable salary", gross - 52400),
                    ("Chapter VI-A deduction under section 80C", 150000),
                    ("Total taxable income as per Form 16", gross - 202400),
                    (
                        "TDS as per Form 16",
                        "Not legible" if review else 1248000 if nil else 1415000,
                    ),
                ],
            ),
        ],
    )


def credits(name, withheld):
    document(
        name,
        "Form 26AS  /  Annual tax statement",
        "Tax credit summary under Section 203AA",
        [
            (
                "Assessee details",
                [
                    ("Name of assessee", PERSON),
                    ("Permanent account number (PAN)", PAN),
                    ("Financial year", "2024-25"),
                    ("Assessment year", "2025-26"),
                ],
            ),
            (
                "Part A  /  Salary credits",
                [
                    ("Employer name", EMPLOYER),
                    ("Section", "192"),
                    ("Total TDS on salary", withheld),
                    ("Total non-salary TDS", 0),
                ],
            ),
            (
                "Part C  /  Other payments",
                [
                    ("Advance tax paid", 250000),
                    ("Self assessment tax paid", 35000),
                    ("Total tax credit", withheld + 285000),
                ],
            ),
        ],
    )


def books(name, medical=False, excess=0):
    gross, cash, profit = (
        (7500000, 375000, 4775000)
        if medical
        else (30000000, 1500000 + excess, 10010000)
    )
    business = (
        "North Lake Medical Practice" if medical else "South Bay Wholesale Traders"
    )
    costs = [
        ("Purchases", 650000 if medical else 16350000),
        ("Salaries and wages", 1050000 if medical else 1750000),
        ("Rent paid", 600000 if medical else 950000),
        ("Depreciation", 250000 if medical else 600000),
    ]
    costs.append(("Other expenses", gross - profit - sum(v for _, v in costs)))
    document(
        name,
        "Profit and loss account",
        business + "   |   Year ended 31 March 2025",
        [
            (
                "Proprietorship",
                [
                    ("Proprietor name", PERSON),
                    ("Proprietor PAN", PAN),
                    (
                        "Nature of business",
                        "Medical practice" if medical else "Wholesale trading",
                    ),
                ],
            ),
            (
                "Revenue from operations",
                [
                    ("Gross receipts", gross),
                    ("Digital receipts", gross - cash),
                    ("Cash receipts", cash),
                    ("Other income", 0),
                ],
            ),
            (
                "Operating expenses",
                [
                    *costs,
                    ("Total expenses", gross - profit),
                    ("Net profit before tax", profit),
                ],
            ),
        ],
    )


def gains():
    document(
        "equity-split",
        "Capital gains statement",
        "Listed equity   |   Securities transaction tax paid",
        [
            ("Account holder", [("Name", PERSON), ("PAN", PAN)]),
            (
                "Section 111A  /  Short term capital gains",
                [
                    ("Transfer date", "18 June 2024"),
                    ("Sale consideration", 2600000),
                    ("Cost of acquisition", 1800000),
                    ("Short term capital gain before 23 July 2024", 800000),
                    ("Transfer date", "08 October 2024"),
                    ("Sale consideration", 3200000),
                    ("Cost of acquisition", 2000000),
                    ("Short term capital gain from 23 July 2024", 1200000),
                ],
            ),
            (
                "Section 112A  /  Long term capital gains",
                [
                    ("Transfer date", "19 February 2025"),
                    ("Sale consideration", 4000000),
                    ("Cost of acquisition", 2875000),
                    ("Long term capital gain from 23 July 2024", 1125000),
                ],
            ),
        ],
    )


def reference_sheet():
    """A printable checklist kept outside the input folder."""
    rows = [
        (
            "01",
            "salary-5085 + credits-matched",
            "Matched credits",
            "2",
            "12,48,000",
            "Refund 4,52,000",
        ),
        (
            "02",
            "salary-5085 + credits-short",
            "TDS short by 2,00,000",
            "-",
            "Blocked",
            "No downloads",
        ),
        ("03", "salary-nil", "Withholding equals tax", "2", "12,48,000", "Nil balance"),
        (
            "04",
            "salary-review",
            "Enter TDS 14,15,000",
            "2",
            "14,00,142",
            "Refund 14,860",
        ),
        (
            "05",
            "salary-5085",
            "80G, category D / OLD",
            "1",
            "12,65,971",
            "Refund 1,49,030",
        ),
        (
            "06",
            "salary-5085 + equity-split",
            "Check both transfer periods",
            "2",
            "19,19,632",
            "Pay 5,04,630",
        ),
        ("07", "trader-limit", "Opt in to 44AD", "4", "2,48,560", "Pay 2,48,560"),
        (
            "08",
            "trader-limit",
            "Declare actual profit",
            "3",
            "30,87,760",
            "Pay 30,87,760",
        ),
        (
            "09",
            "trader-over",
            "No 44AD choice expected",
            "3",
            "30,87,760",
            "Pay 30,87,760",
        ),
        ("10", "profession-limit", "Opt in to 44ADA", "4", "8,47,600", "Pay 8,47,600"),
        (
            "11",
            "profession-limit",
            "Declare actual profit",
            "3",
            "11,67,400",
            "Pay 11,67,400",
        ),
        (
            "12",
            "profession-limit + both files in 01",
            "Opt in to 44ADA",
            "3",
            "26,51,792",
            "Pay 9,51,790",
        ),
    ]
    out = DEST.parent
    page = Canvas(
        str(out / "expected-results.pdf"), pagesize=landscape(A4), invariant=True
    )
    page.setTitle("ITR Agent | Live browser checks")
    w, h = landscape(A4)

    def box(x, y, width, height, color):
        page.setFillColor(HexColor(color))
        page.rect(x, y, width, height, fill=1, stroke=0)

    def label(x, y, value, size=10, bold=False, color="#18374D", right=False):
        page.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        page.setFillColor(HexColor(color))
        (page.drawRightString if right else page.drawString)(x, y, value)

    box(0, h - 86, w, 86, "#12334A")
    label(31, 565, "ITR AGENT    /    LIVE TESTS", 10, True, "#70DFCC")
    label(31, 530, "Expected results for 12 browser cases", 23, True, "#FFFFFF")
    label(810, 565, "FY 2024-25    /    AY 2025-26", 10, True, "#FFFFFF", True)
    label(
        810,
        531,
        "Reference only. Upload the files in the PDFs folder.",
        10,
        False,
        "#DFEFF7",
        True,
    )
    label(
        31,
        488,
        "Start a fresh live session for each row. Select the new regime except in 05. Amounts are in rupees, rounded as displayed.",
        10,
        True,
    )
    label(
        31,
        471,
        "Use age 38 and resident in India. Report no rent, extra income, interest or additional deductions apart from the donation in 05.",
        10,
    )
    box(31, 429, 779, 26, "#0B625F")

    def cells(y, vals, header=False):
        for col, (x, value) in enumerate(zip([41, 80, 317, 522, 653, 799], vals)):
            color = "#FFFFFF" if header else "#18374D"
            if col == 5 and not header:
                color = (
                    "#086E69"
                    if value.startswith("Refund")
                    else "#98432A"
                    if value.startswith("Pay")
                    else "#18374D"
                )
            label(
                x,
                y,
                value,
                9 if header else 10,
                header or col in [1, 5],
                color,
                col >= 4,
            )

    cells(
        438,
        [
            "NO.",
            "UPLOAD TOGETHER  /  .pdf",
            "ACTION OR CHECK",
            "ITR",
            "TAX LIABILITY",
            "FINAL BALANCE",
        ],
        True,
    )
    for i, row in enumerate(rows):
        y = 429 - (i + 1) * 24
        box(31, y, 779, 24, "#EFF5F7" if i % 2 == 0 else "#FAFBFC")
        cells(y + 8, row)
    label(31, 120, "What to check", 12, True, "#086E69")
    for i, line in enumerate(
        [
            "01    Total credits are 17,00,000 including 2,50,000 advance tax and 35,000 self-assessment tax. Marginal relief is 1,12,300.",
            "05    Report 4,00,000 by bank transfer to an eligible charity. Confirm category D. Check the old-regime deduction of 2,00,000.",
            "06    Check 8,00,000 and 12,00,000 in separate short-term periods, plus 11,25,000 long-term. Total gains tax is 4,85,000.",
            "07 / 09    Cash rises from 15,00,000 to 15,00,001 on 3 crore turnover. Presumptive income in 07 is 18,30,000.",
        ]
    ):
        label(31, 102 - i * 16, line, 9.5)
    box(31, 40, 779, 1, "#CCDDE2")
    label(
        31,
        22,
        "Synthetic software tests only. These figures compare application drafts and exclude interest, fees and other filing adjustments.",
        9,
    )
    label(810, 22, "1 / 1", 9, True, right=True)
    page.save()


def package():
    out = DEST.parent
    files = (
        "credits-matched",
        "credits-short",
        "equity-split",
        "profession-limit",
        "salary-5085",
        "salary-nil",
        "salary-review",
        "trader-limit",
        "trader-over",
    )
    with ZipFile(
        out / "ITR-high-value-tests.zip", "w", compression=ZIP_DEFLATED
    ) as archive:
        archive.write(out / "expected-results.pdf", "expected-results.pdf")
        for name in files:
            archive.write(DEST / (name + ".pdf"), "PDFs/" + name + ".pdf")


if __name__ == "__main__":
    salary()
    salary(review=True)
    salary(nil=True)
    credits("credits-matched", 1415000)
    credits("credits-short", 1215000)
    books("trader-limit")
    books("trader-over", excess=1)
    books("profession-limit", medical=True)
    gains()
    reference_sheet()
    package()
