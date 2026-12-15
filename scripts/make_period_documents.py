"""Make synthetic labelled summaries. These are test inputs, not official layouts."""
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4

from tax.policies import REGISTRY

ROOT = Path(__file__).resolve().parents[1] / "frontend" / "public" / "samples"


def render(path, policy, title, fields):
    canvas = Canvas(str(path), pagesize=A4, invariant=1)
    canvas.setFillColorRGB(.06, .18, .25)
    canvas.rect(0, 698, 596, 144, fill=1, stroke=0)
    canvas.setFillColorRGB(1, 1, 1)
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawString(46, 798, "SYNTHETIC TEST INPUT    /    " + policy.label)
    canvas.setFont("Helvetica-Bold", 21)
    canvas.drawString(46, 751, title)
    canvas.setFillColorRGB(.10, .18, .27)
    canvas.setFont("Helvetica", 12)
    for i, (name, value) in enumerate(fields):
        y = 638 - i * 40
        canvas.drawString(46, y, name + ": " + value)
        canvas.setStrokeColorRGB(.8, .84, .87)
        canvas.line(46, y - 14, 546, y - 14)
    canvas.setFont("Helvetica", 10)
    canvas.drawString(46, 84, "Illustrative labelled summary for testing only. No official certificate or filing validity.")
    canvas.drawString(46, 64, "All monetary values are annual amounts in Indian rupees.")
    canvas.save()


if __name__ == "__main__":
    for policy in REGISTRY.values():
        suffix = policy.year[:4]
        render(ROOT / f"salary_{suffix}.pdf", policy, f"Form {policy.forms[0]} - Salary summary", [
            ("Employee PAN", "ABCPS1234F"), ("Gross salary", "1500000"),
            ("Basic salary", "750000"), ("HRA received", "300000"),
            ("Professional tax", "2400"), ("Eligible investments", "150000"),
            ("Total tax deducted at source", "110000")])
        render(ROOT / f"credits_{suffix}.pdf", policy, f"Form {policy.forms[2]} - Annual statement", [
            ("Taxpayer PAN", "ABCPS1234F"), ("TDS on salary", "110000"),
            ("Non-salary TDS", "0"), ("Total TCS", "0"),
            ("Advance tax paid", "0"), ("Self-assessment tax", "0")])
