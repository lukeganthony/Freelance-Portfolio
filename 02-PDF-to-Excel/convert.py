"""Convert the invoice report PDF to Excel with pdfplumber and pandas.

Values are never silently filled or corrected. A blank that follows exactly from the
other numbers on its line is calculated and labelled; everything doubtful is reported.
"""
import argparse, re
from datetime import datetime
from pathlib import Path

import pandas as pd
import pdfplumber
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent
HEADS = ["Description", "Quantity", "Unit Price", "Total"]
HEADER_RE = re.compile(r"Invoice:\s*(\S+)\s+Date:\s*(.*?)\s*Customer:\s*(.*)$")
GRAND_RE = re.compile(r"Report grand total:\s*(\S+)")


def money(s):
    s = s.strip()
    if re.fullmatch(r"€(\d{1,3}(,\d{3})*|\d+)\.\d{2}", s):
        return float(s[1:].replace(",", ""))
    return None


def quantity(s):
    return int(s) if re.fullmatch(r"\d+", s.strip()) and int(s) > 0 else None


def extract(path):
    """Read headings and tables in page order. A table with no new heading continues the last invoice."""
    invoices, lines, grand, current = [], [], None, None
    with pdfplumber.open(path) as pdf:
        pages = len(pdf.pages)
        for pno, page in enumerate(pdf.pages, 1):
            tables = page.find_tables()
            items = [(t.bbox[1], "table", t) for t in tables]
            for line in page.extract_text_lines():
                inside = any(t.bbox[1] <= line["top"] <= t.bbox[3] for t in tables)
                if not inside:
                    items.append((line["top"], "text", line["text"]))
            for _, kind, obj in sorted(items, key=lambda x: x[0]):
                if kind == "text":
                    if m := HEADER_RE.search(obj):
                        current = {"number": m[1], "date_text": m[2], "customer": m[3], "page": pno,
                                   "printed_total": None}
                        invoices.append(current)
                    elif m := GRAND_RE.search(obj):
                        grand = money(m[1])
                    continue
                for row in obj.extract():
                    cells = [" ".join((c or "").split()) for c in row]
                    if cells == HEADS:
                        continue
                    if len(cells) != 4 or current is None:
                        raise SystemExit(f"Unexpected table layout on page {pno}: {cells}")
                    if cells[0] == "Invoice total":
                        current["printed_total"] = money(cells[3])
                    else:
                        lines.append({"number": current["number"], "page": pno, "description": cells[0],
                                      "raw_qty": cells[1], "raw_price": cells[2], "raw_total": cells[3]})
    if not lines:
        raise SystemExit("No invoice tables found. Scanned or differently laid out PDFs are not supported.")
    return invoices, lines, grand, pages


def validate(invoices, lines, grand):
    issues = []

    def issue(page, number, line_no, field, printed, kind, action):
        issues.append({"Page": page, "Invoice": number, "Line": line_no, "Field": field,
                       "Printed in PDF": printed or "(blank)", "Problem": kind, "What was done": action})

    for inv in invoices:
        try:
            inv["date"] = datetime.strptime(inv["date_text"], "%d %b %Y").date()
        except ValueError:
            inv["date"] = None
            issue(inv["page"], inv["number"], None, "Date", inv["date_text"], "Missing or unreadable", "Left blank")
        if not inv["customer"]:
            inv["customer"] = None
            issue(inv["page"], inv["number"], None, "Customer", "", "Missing", "Left blank")
    seen = {}
    for ln in lines:
        seen[ln["number"]] = ln["line_no"] = seen.get(ln["number"], 0) + 1
        ln["qty"], ln["price"], ln["total"] = quantity(ln["raw_qty"]), money(ln["raw_price"]), money(ln["raw_total"])
        q, p, t = ln["qty"], ln["price"], ln["total"]
        derived = None
        if q is None and p and t is not None and abs(round(t / p) * p - t) < 0.005 and round(t / p) > 0:
            ln["qty"], derived = round(t / p), ("qty", "Quantity", "raw_qty")
        elif p is None and q and t is not None and abs(round(t / q, 2) * q - t) < 0.005:
            ln["price"], derived = round(t / q, 2), ("price", "Unit Price", "raw_price")
        elif t is None and q and p is not None:
            ln["total"], derived = round(q * p, 2), ("total", "Total", "raw_total")
        notes = []
        for key, label, raw in [("qty", "Quantity", "raw_qty"), ("price", "Unit Price", "raw_price"),
                                ("total", "Total", "raw_total")]:
            if derived and derived[0] == key:
                notes.append(f"{label} calculated")
                issue(ln["page"], ln["number"], ln["line_no"], label, ln[raw], "Missing or unreadable",
                      f"Calculated as {ln[key] if key == 'qty' else format(ln[key], '.2f')} from the other two values: confirm")
            elif ln[key] is None:
                notes.append(f"{label} unknown")
                issue(ln["page"], ln["number"], ln["line_no"], label, ln[raw], "Missing or unreadable", "Left blank")
        q, p, t = ln["qty"], ln["price"], ln["total"]
        if None not in (q, p, t) and abs(q * p - t) >= 0.005:
            notes.append("Total does not match")
            issue(ln["page"], ln["number"], ln["line_no"], "Total", ln["raw_total"],
                  f"Quantity x price is {q * p:.2f}", "Kept as printed")
        ln["status"] = "; ".join(notes) or "OK"
    for inv in invoices:
        own = [ln["total"] for ln in lines if ln["number"] == inv["number"]]
        inv["line_sum"] = round(sum(x or 0 for x in own), 2)
        if inv["printed_total"] is None:
            issue(inv["page"], inv["number"], None, "Invoice total", "", "Missing or unreadable", "Left blank")
        elif abs(inv["line_sum"] - inv["printed_total"]) >= 0.005:
            issue(inv["page"], inv["number"], None, "Invoice total", f"€{inv['printed_total']:,.2f}",
                  f"Lines add to {inv['line_sum']:.2f}", "Kept as printed")
    printed = round(sum(i["printed_total"] or 0 for i in invoices), 2)
    if grand is None or abs(printed - grand) >= 0.005:
        issue(None, "(report)", None, "Grand total", "" if grand is None else f"€{grand:,.2f}",
              f"Invoice totals add to {printed:.2f}", "Check for missed invoices")
    issues.sort(key=lambda i: (i["Page"] or 99, i["Invoice"], i["Line"] or 999))
    return issues


EURO, DATE = '€#,##0.00;-€#,##0.00;€0.00', "dd-mmm-yyyy"


def style(ws, widths, formats=None, header_row=1):
    for row in ws.iter_rows():
        for c in row:
            c.font = Font(name="Arial", size=10)
            c.alignment = Alignment(vertical="top", wrap_text=True)
    for c in ws[header_row]:
        c.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F3A5F")
    for j, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    for col, fmt in (formats or {}).items():
        for row in range(header_row + 1, ws.max_row + 1):
            ws.cell(row, col).number_format = fmt
    ws.freeze_panes = ws.cell(header_row + 1, 1)
    ws.page_setup.orientation = "landscape"
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = f"{header_row}:{header_row}"


def write_excel(invoices, lines, issues, grand, path):
    by_no = {i["number"]: i for i in invoices}
    n, m = len(lines) + 1, len(invoices) + 1
    items = pd.DataFrame([{
        "Invoice": x["number"], "Date": by_no[x["number"]]["date"], "Customer": by_no[x["number"]]["customer"],
        "Line": x["line_no"], "Description": x["description"], "Quantity": x["qty"], "Unit Price": x["price"],
        "Total": x["total"], "Status": x["status"], "PDF Page": x["page"]} for x in lines])
    heads = pd.DataFrame([{
        "Invoice": v["number"], "Date": v["date"], "Customer": v["customer"], "Printed Total": v["printed_total"],
        "Sum of Lines": f"=SUMIFS('Line Items'!$H$2:$H${n},'Line Items'!$A$2:$A${n},A{r})",
        "Difference": f"=ROUND(E{r}-D{r},2)", "Check": f'=IF(F{r}=0,"Matches","CHECK")', "PDF Page": v["page"]}
        for r, v in enumerate(invoices, 2)])
    summary = pd.DataFrame([
        ("Invoices", f"=COUNTA(Invoices!A2:A{m})"), ("Line items", f"=COUNTA('Line Items'!A2:A{n})"),
        ("Sum of line totals", f"=SUM('Line Items'!H2:H{n})"), ("Sum of printed invoice totals", f"=SUM(Invoices!D2:D{m})"),
        ("Grand total printed in PDF", grand), ("Difference (lines - grand total)", "=ROUND(B4-B6,2)"),
        ("Invoices that do not reconcile", f'=COUNTIF(Invoices!G2:G{m},"CHECK")'),
        ("Items in the Issues tab", len(issues))], columns=["Measure (fictional data)", "Value"])
    cols = ["Page", "Invoice", "Line", "Field", "Printed in PDF", "Problem", "What was done"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(path, engine="openpyxl") as xl:
        for name, df in [("Summary", summary), ("Line Items", items), ("Invoices", heads),
                         ("Issues", pd.DataFrame(issues, columns=cols))]:
            df.to_excel(xl, sheet_name=name, index=False)
        s = xl.sheets
        style(s["Summary"], [38, 20])
        for r in (4, 5, 6, 7):
            s["Summary"].cell(r, 2).number_format = EURO
        style(s["Line Items"], [15, 13, 30, 6, 52, 10, 12, 13, 24, 9], {2: DATE, 7: EURO, 8: EURO})
        style(s["Invoices"], [15, 13, 30, 15, 15, 12, 10, 9], {2: DATE, 4: EURO, 5: EURO, 6: EURO})
        style(s["Issues"], [7, 15, 6, 13, 16, 32, 52])
        for r, ln in enumerate(lines, 2):
            if ln["status"] != "OK":
                for c in s["Line Items"][r]:
                    c.fill = PatternFill("solid", fgColor="FFF2CC")
        for name in ("Line Items", "Invoices", "Issues"):
            s[name].auto_filter.ref = s[name].dimensions


def write_report(invoices, lines, issues, grand, pages, path, source):
    printed = sum(v["printed_total"] or 0 for v in invoices)
    line_sum = sum(x["total"] or 0 for x in lines)
    out = ["# Extraction Report", "", f"Source: `{source}` (fictional data)", "",
           f"- Pages read: {pages}", f"- Invoices found: {len(invoices)}", f"- Line items extracted: {len(lines)}",
           f"- Sum of extracted line totals: €{line_sum:,.2f}", f"- Sum of printed invoice totals: €{printed:,.2f}",
           f"- Grand total printed in PDF: " + ("not found" if grand is None else f"€{grand:,.2f}"),
           "", f"## Uncertain or missing values ({len(issues)})", "",
           "| Page | Invoice | Line | Field | Printed | Problem | What was done |", "|---|---|---|---|---|---|---|"]
    out += ["| " + " | ".join("" if v is None else str(v) for v in i.values()) + " |" for i in issues]
    out += ["", "Calculated values are inferences. Confirm them against the original records.", ""]
    path.write_text("\n".join(out), encoding="utf-8")


def run(pdf, outdir):
    invoices, lines, grand, pages = extract(pdf)
    issues = validate(invoices, lines, grand)
    write_excel(invoices, lines, issues, grand, outdir / "invoices.xlsx")
    write_report(invoices, lines, issues, grand, pages, outdir / "extraction_report.md", pdf.name)
    print(f"{pages} pages, {len(invoices)} invoices, {len(lines)} lines, {len(issues)} issues")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, default=ROOT / "input/invoice_report.pdf")
    ap.add_argument("--outdir", type=Path, default=ROOT / "output")
    a = ap.parse_args()
    run(a.input, a.outdir)
