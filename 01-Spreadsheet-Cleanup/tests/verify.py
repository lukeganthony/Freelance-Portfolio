"""Independent checks on the finished workbook. Run after clean_sales.py:
    python tests/verify.py                 (structure and values)
    python tests/verify.py --recalculated  (also checks formula results; needs a file saved by Excel/LibreOffice)
"""
import argparse, csv, sys
from datetime import date
from pathlib import Path
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import clean_sales as cs

ap = argparse.ArgumentParser()
ap.add_argument("--raw", type=Path, default=ROOT / "data/raw_sales_messy.csv")
ap.add_argument("--truth", type=Path, default=ROOT / "tests/ground_truth.csv")
ap.add_argument("--workbook", type=Path, default=ROOT / "output/cleaned_sales.xlsx")
ap.add_argument("--recalculated", action="store_true")
a = ap.parse_args()
failures = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail and not ok else ""))
    if not ok:
        failures.append(name)


# Parsers
for text, want in [("€1,234.50", 1234.5), ("1.234,50 €", 1234.5), ("EUR 6.50", 6.5), ("1,249.00 EUR", 1249.0),
                   ("12,75", 12.75), ("$10.00", None), ("£10", None), ("-5", None), ("abc", None)]:
    check(f"money {text!r} -> {want}", cs.parse_money(text) == want, str(cs.parse_money(text)))
for text in ["2026-03-04", "04/03/2026", "04-03-2026", "04.03.26", "4 Mar 2026", "March 4, 2026", "2026/03/04"]:
    check(f"date {text!r}", cs.parse_date(text) == date(2026, 3, 4))
check("impossible date rejected", cs.parse_date("31/02/2026") is None)
check("unknown product rejected", cs.PRODUCT_LOOKUP.get(cs.norm("Gaming Desk")) is None)

raw = list(csv.DictReader(open(a.raw, encoding="utf-8")))
truth = {r["Order ID"]: r for r in csv.DictReader(open(a.truth, encoding="utf-8"))}
wb = load_workbook(a.workbook)


def records(sheet):
    it = wb[sheet].iter_rows(values_only=True)
    head = next(it)
    return [dict(zip(head, r)) for r in it]


clean, dups = records("Clean Sales"), records("Duplicates Removed")
check("dataset has at least 100 rows", len(raw) >= 100, str(len(raw)))
check("rows reconcile: received = kept + removed", len(raw) == len(clean) + len(dups))
check("original data preserved", len(records("Original Data")) == len(raw))
check("every true order is present", {r["Order ID"] for r in clean} == set(truth))
check("planted duplicates removed (14)", len(dups) == 14, str(len(dups)))
ids = [r["Order ID"] for r in clean]
repeated = [r for r in clean if ids.count(r["Order ID"]) > 1]
check("only the 2 conflicting IDs repeat, all flagged",
      len(repeated) == 4 and all("conflicting" in r["Review Notes"] for r in repeated), str(len(repeated)))

wrong = []
for r in clean:
    t, notes = truth[r["Order ID"]], r["Review Notes"] or ""
    q, p, total = r["Quantity"], r["Unit Price"], r["Total"]
    if isinstance(total, str) and total.startswith("="):
        total = round(q * p, 2)
    got = {"Order Date": r["Order Date"].date().isoformat() if r["Order Date"] else None,
           "Customer ID": r["Customer ID"], "Region": r["Region"], "Product": r["Product"], "Quantity": q,
           "Unit Price": p, "Total": total, "Sales Rep": r["Sales Rep"]}
    for field, v in got.items():
        if v is None:
            if f"{field} missing" not in notes:
                wrong.append((r["Order ID"], field, "blank but not flagged"))
            continue
        want = t[field]
        same = float(want) == v if field in ("Quantity", "Unit Price", "Total") else want == v
        known = field in ("Quantity", "Total") and ("conflicting" in notes or "does not equal" in notes)
        if not same and not known:
            wrong.append((r["Order ID"], field, v, want))
check("cleaned values match ground truth", not wrong, str(wrong[:5]))
check("planted wrong totals flagged (3)", sum("does not equal" in (r["Review Notes"] or "") for r in clean) == 3)
check("status matches notes", all((r["Status"] == "Review") == bool(r["Review Notes"]) for r in clean))
ws = wb["Clean Sales"]
check("header frozen and filter on", ws.freeze_panes == "B2" and bool(ws.auto_filter.ref))
check("date and euro formats applied", ws["B2"].number_format == cs.DATE and ws["G2"].number_format == cs.EURO)
check("summary chart present", len(wb["Summary"]._charts) == 1)

if a.recalculated:
    v = load_workbook(a.workbook, data_only=True)
    s, rows = v["Summary"], list(v["Clean Sales"].iter_rows(min_row=2, values_only=True))
    ok_total = round(sum(r[7] or 0 for r in rows if r[9] == "OK"), 2)
    rev_total = round(sum(r[7] or 0 for r in rows if r[9] == "Review"), 2)
    check("confirmed sales KPI", round(s["B5"].value, 2) == ok_total, f"{s['B5'].value} vs {ok_total}")
    check("review value KPI", round(s["B6"].value, 2) == rev_total)
    check("row count KPIs", (s["B7"].value, s["B8"].value, s["B9"].value) ==
          (sum(r[9] == "OK" for r in rows), sum(r[9] == "Review" for r in rows), len(dups)))
    totals = [round(s.cell(i, 2).value, 2) for i in range(1, s.max_row + 1) if s.cell(i, 1).value == "Total"]
    check("product and month breakdowns both add to the KPI", totals == [ok_total] * 2, f"{totals} vs {ok_total}")
    errs = [c.coordinate for w in v for row in w for c in row if str(c.value).startswith("#")]
    check("no formula errors", not errs, str(errs[:5]))

print(f"\n{len(failures)} failure(s)")
sys.exit(1 if failures else 0)
