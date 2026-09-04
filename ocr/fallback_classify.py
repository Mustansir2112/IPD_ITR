"""Keyword classification, used when the local classifier model is unavailable.

Ollama going down should not silently change the answer a taxpayer gets. Before
this existed, a failed classification call defaulted every document to
"unknown", which routed a business taxpayer down the salaried track and
produced a return showing no income at all -- wrong, and quiet about it.

These signals are deliberately narrow: a phrase only appears here if it would
be odd to find it on a different document type. Scoring beats a first-match
rule because several tax documents share generic words like "total" or
"assessment year".
"""

# (phrase, weight). Weight 3 means the phrase alone is close to decisive.
_SIGNALS: dict[str, list[tuple[str, int]]] = {
    "form16_parta": [
        ("certificate under section 203", 3), ("tan of deductor", 3),
        ("amount paid / credited", 3), ("amount paid/credited", 3),
        ("challan identification", 2), ("book identification", 2),
        ("quarterly statements", 2), ("deductor", 1), ("part a", 1),
        ("tax deducted", 1), ("tax deposited", 1),
    ],
    "form16_partb": [
        ("section 17(1)", 3), ("gross salary", 3), ("chapter vi-a", 3),
        ("part b", 2), ("annexure", 1), ("standard deduction", 2),
        ("allowances exempt", 2), ("house rent allowance", 1),
        ("net taxable salary", 2), ("professional tax", 1),
    ],
    "form26as": [
        ("form 26as", 3), ("annual tax statement", 3), ("section 203aa", 3),
        ("tax credit", 2), ("permanent account number", 1),
        ("advance tax", 1), ("self assessment tax", 1),
    ],
    "bank_statement": [
        ("statement of account", 3), ("closing balance", 3),
        ("opening balance", 2), ("ifsc", 2), ("withdrawal", 2),
        ("deposit", 1), ("transaction date", 2), ("narration", 2),
    ],
    "pl_statement": [
        ("profit and loss", 3), ("profit & loss", 3), ("p&l account", 3),
        ("trading account", 3), ("gross profit", 3), ("net profit", 3),
        ("revenue from operations", 3), ("turnover", 2), ("gross receipts", 2),
        ("total expenses", 2), ("depreciation", 1), ("sales", 1),
        # A monthly turnover / revenue register is not laid out like a formal
        # P&L but carries the same two numbers a presumptive computation needs,
        # and small businesses hand one over far more often than a signed P&L.
        ("turnover report", 3), ("business turnover", 3), ("gstin", 2),
        ("revenue", 1), ("expenses", 1),
    ],
    "balance_sheet": [
        ("balance sheet", 3), ("current liabilities", 3), ("fixed assets", 3),
        ("current assets", 3), ("capital account", 2), ("net worth", 2),
        ("liabilities", 1), ("reserves and surplus", 2),
    ],
    "tax_audit_report": [
        ("form 3cd", 3), ("form 3cb", 3), ("form 3ca", 3),
        ("tax audit", 3), ("audit report", 2),
        # A statutory audit report is not a 3CD, but it is still the auditor's
        # document and belongs on the business track rather than in "unknown".
        ("auditor's report", 3), ("auditors report", 3),
        ("independent auditor", 3), ("udin", 2), ("chartered accountant", 2),
        ("firm reg", 1), ("opinion", 1),
    ],
    "capital_gains_statement": [
        ("capital gain", 3), ("short term capital", 3), ("long term capital", 3),
        ("sale consideration", 2), ("cost of acquisition", 2),
        ("isin", 2), ("securities transaction tax", 2),
    ],
    # Covers both a monthly pay slip and an employer's salary certificate /
    # income proof letter. They are the same thing for our purposes: a monthly
    # figure signed by the employer, used when no Form 16 was issued.
    "salary_slip": [
        ("pay slip", 3), ("payslip", 3), ("salary slip", 3),
        ("net pay", 2), ("earnings", 1), ("deductions", 1),
        ("salary certificate", 3), ("income proof", 3),
        ("gross monthly income", 3), ("net monthly income", 2),
        ("monthly salary", 2), ("employee name", 1), ("designation", 1),
    ],
}

# Below this, the evidence is too thin to overrule "unknown".
_MIN_SCORE = 4


def classify_by_keywords(text: str) -> str | None:
    """Best-guess document type from its text, or None when unsure.

    Returning None rather than a guess matters: a wrong confident label sends
    the taxpayer down the wrong track, which is worse than admitting ignorance.
    """
    if not text or not text.strip():
        return None

    lowered = text.lower()
    scores = {
        label: sum(weight for phrase, weight in signals if phrase in lowered)
        for label, signals in _SIGNALS.items()
    }

    best = max(scores, key=lambda label: scores[label])
    if scores[best] < _MIN_SCORE:
        return None

    # A near-tie means the signals contradict each other; say nothing rather
    # than pick arbitrarily between two plausible document types.
    runner_up = max((s for label, s in scores.items() if label != best), default=0)
    if scores[best] - runner_up < 2:
        return None

    return best


def looks_like_business_document(text: str) -> bool:
    """True when the text carries business-income signals, whatever it was
    labelled. Lets the business track pick up a document the classifier could
    not identify."""
    if not text:
        return False
    lowered = text.lower()
    business_labels = ("pl_statement", "balance_sheet", "tax_audit_report")
    return any(
        sum(weight for phrase, weight in _SIGNALS[label] if phrase in lowered) >= _MIN_SCORE
        for label in business_labels
    )
