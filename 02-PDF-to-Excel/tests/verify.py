"""Compare the workbook with the known correct data. Needs a workbook with calculated
formulas (saved by Excel or LibreOffice): python tests/verify.py
"""
import argparse, json, subprocess, sys
from datetime import date
from pathlib import Path
import pdfplumber
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("--pdf", type=Path, default=ROOT / "input/invoice_report.pdf")
ap.add_argument("--truth", type=Path, default=ROOT / "tests/ground_truth.json")
ap.add_argument("--workbook", type=Path, default=ROOT / "output/invoices.xlsx")
a = ap.parse_args()
failures = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail and not ok else ""))
    if not ok:
        failures.append(name)


data = json.loads(a.truth.read_text(encoding="utf-8"))
truth, planted = data["invoices"], {(i, j, f): v for i, j, f, v in data["planted"]}
wb = load_workbook(a.workbook, data_only=True)
rows = lambda s: list(wb[s].iter_rows(min_row=2, values_only=True))
lines, invs, issues = rows("Line Items"), rows("Invoices"), rows("Issues")
want = [(i, j, inv, ln) for i, inv in enumerate(truth) for j, ln in enumerate(inv["lines"])]

with pdfplumber.open(a.pdf) as pdf:
    check("PDF has five pages", len(pdf.pages) == 5, str(len(pdf.pages)))
check("invoice count", len(invs) == len(truth), f"{len(invs)} vs {len(truth)}")
check("line count", len(lines) == len(want), f"{len(lines)} vs {len(want)}")
wrong = []
for row, (i, j, inv, ln) in zip(lines, want):
    number, when, who, line_no, desc, qty, price, total = row[:8]
    exp_total = ln["total"] + (10 if (i, j, "wrong_total") in planted else 0)
    exp = (inv["number"], None if (i, None, "date") in planted else date.fromisoformat(inv["date"]),
           None if (i, None, "customer") in planted else inv["customer"], j + 1, ln["description"],
           ln["quantity"], ln["unit_price"], round(exp_total, 2))
    got = (number, when.date() if when else None, who, line_no, desc, qty, price, total)
    if got != exp:
        wrong.append((got, exp))
check("every extracted field of every line is correct", not wrong, str(wrong[:2]))
check("printed invoice totals correct", [r[3] for r in invs] == [v["total"] for v in truth])
bad = {truth[i]["number"] for i, j, f in planted if f == "wrong_total"}
check("only the planted invoice fails reconciliation", {r[0] for r in invs if r[6] == "CHECK"} == bad)
flagged = {(r[1], r[2], r[3]) for r in issues}
expected = set()
for (i, j, f) in planted:
    label = {"quantity": "Quantity", "unit_price": "Unit Price", "total": "Total", "wrong_total": "Total",
             "date": "Date", "customer": "Customer"}[f]
    expected.add((truth[i]["number"], None if j is None else j + 1, label))
expected |= {(n, None, "Invoice total") for n in bad}
check("issues are exactly the planted problems", flagged == expected, str(flagged ^ expected))
s = wb["Summary"]
grand = round(sum(v["total"] for v in truth), 2)
check("grand total printed in PDF read correctly", s["B6"].value == grand)
check("sum of printed invoice totals equals grand total", round(s["B5"].value, 2) == grand)
check("line sum differs from grand total only by the planted EUR 10", round(s["B7"].value, 2) == 10)
text = subprocess.run(["pdftotext", "-layout", str(a.pdf), "-"], capture_output=True, text=True).stdout
check("second PDF reader agrees on number of invoice totals", text.count("Invoice total") == len(truth))
print(f"\n{len(failures)} failure(s)")
sys.exit(1 if failures else 0)
