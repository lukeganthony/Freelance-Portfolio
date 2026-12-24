"""Clean a messy sales CSV into a formatted Excel workbook plus a QC report.

Principle: never invent data. A blank is filled only when it follows from the other
numbers on the same row; everything else is flagged for a person to check.
"""
import argparse, re
from collections import Counter
from datetime import date, datetime
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent
FIELDS = ["Order ID", "Order Date", "Customer ID", "Region", "Product", "Quantity", "Unit Price", "Total", "Sales Rep"]
MISSING = {"", "n/a", "na", "-", "null", "none", "nan"}
REGIONS = {"leinster": "Leinster", "munster": "Munster", "connacht": "Connacht", "ulster": "Ulster"}
ALIASES = {  # canonical name: accepted variants. Unlisted names are flagged, never guessed.
    "A4 Copy Paper (500 sheets)": ["a4 copy paper", "a4 paper 500", "copy paper a4", "a4 copy paper 500 sheets"],
    "Ergonomic Office Chair": ["ergonomic office chair", "ergonomic chair", "office chair ergonomic", "ergo chair"],
    "Standing Desk": ["standing desk", "stand up desk"],
    "Wireless Mouse": ["wireless mouse", "mouse wireless"],
    "LED Desk Lamp": ["led desk lamp", "desk lamp led", "led lamp"],
    "Ballpoint Pens (Box of 50)": ["ballpoint pens", "ball point pens x50", "pens ballpoint", "ballpoint pens box of 50"],
}


def norm(s):
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s.lower()).split())


PRODUCT_LOOKUP = {norm(v): name for name, vs in ALIASES.items() for v in vs + [name]}
DATE_FORMATS = ["%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%y", "%d %b %Y", "%B %d, %Y"]


def parse_date(s):
    for f in DATE_FORMATS:
        try:
            return datetime.strptime(s, f).date()
        except ValueError:
            pass
    return None


def parse_money(s):
    """EUR amounts in English (1,234.50) or European (1.234,50) style. Other input -> None."""
    t = re.sub(r"€|EUR|\s", "", s, flags=re.I)
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d{1,2})?|\d+(\.\d{1,2})?", t):
        return float(t.replace(",", ""))
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d{1,2})?|\d+(,\d{1,2})?", t):
        return float(t.replace(".", "").replace(",", "."))
    return None


def parse_qty(s):
    return int(s) if re.fullmatch(r"\d+", s) and int(s) > 0 else None


def clean_row(src_row, rec, log):
    out, issues = {}, []
    oid = rec["Order ID"].strip()

    def change(field, old, new, rule):
        log.append([src_row, oid, field, old, new, rule])

    for field in FIELDS:
        old = rec[field]
        s = old.strip()
        blank = s.lower() in MISSING
        if field in ("Order ID", "Customer ID", "Sales Rep"):
            new = None if blank else s
        elif field == "Region":
            new = None if blank else REGIONS.get(s.lower())
        elif field == "Product":
            new = None if blank else PRODUCT_LOOKUP.get(norm(s))
        elif field == "Order Date":
            new = None if blank else parse_date(s)
        elif field == "Quantity":
            new = None if blank else parse_qty(s)
        else:
            new = None if blank else parse_money(s)
        out[field] = new
        if new is None:
            issues.append(f"{field} missing" if blank else f"{field} not recognised: '{s}'")
            if old:
                change(field, old, "(blank)", "Placeholder or unreadable value cleared")
        elif field in ("Order Date", "Unit Price", "Total"):
            shown = new.isoformat() if field == "Order Date" else f"{new:.2f}"
            if old != shown:
                change(field, old, shown, "Date standardised" if field == "Order Date" else "Currency converted to a number")
        elif str(new) != old:
            change(field, old, str(new), "Product name standardised" if field == "Product" else "Text tidied")

    q, p, t = out["Quantity"], out["Unit Price"], out["Total"]
    derived = None
    if t is None and q and p is not None:
        out["Total"], derived = round(q * p, 2), "Total"
    elif p is None and q and t is not None and abs(round(t / q, 2) * q - t) < 0.005:
        out["Unit Price"], derived = round(t / q, 2), "Unit Price"
    elif q is None and p and t is not None:
        n = round(t / p)
        if n > 0 and abs(n * p - t) < 0.005:
            out["Quantity"], derived = n, "Quantity"
    if derived:
        issues = [i for i in issues if not i.startswith(derived + " ")]
        change(derived, "(blank)", str(out[derived]) if derived == "Quantity" else f"{out[derived]:.2f}", "Calculated from the other two values on this row")

    q, p, t = out["Quantity"], out["Unit Price"], out["Total"]
    if None not in (q, p, t) and abs(q * p - t) >= 0.005:
        issues.append(f"Total {t:.2f} does not equal quantity x price {q * p:.2f}")
    out["issues"], out["src_row"] = issues, src_row
    return out


def clean(df):
    log, rows, dups, seen = [], [], [], {}
    for i, rec in enumerate(df.to_dict("records")):
        r = clean_row(i + 2, rec, log)  # +2: header row, 1-based like a spreadsheet
        key = tuple(r[f] for f in FIELDS)
        if r["Order ID"] and key in seen:
            exact = all(rec[f] == df.iloc[seen[key] - 2][f] for f in FIELDS)
            dups.append([r["src_row"], r["Order ID"], seen[key], "Exact copy" if exact else "Same values, typed differently"])
        else:
            seen.setdefault(key, r["src_row"])
            rows.append(r)
    ids = Counter(r["Order ID"] for r in rows if r["Order ID"])
    for r in rows:
        if ids[r["Order ID"]] > 1:
            r["issues"].append("Order ID appears with conflicting values")
    rows.sort(key=lambda r: (r["Order ID"] or "", r["src_row"]))
    return rows, dups, log


# ---------- Excel output ----------
NAVY, WHITE = "1F3A5F", "FFFFFF"
HEAD_FILL = PatternFill("solid", fgColor=NAVY)
FLAG_FILL = PatternFill("solid", fgColor="FFF2CC")
LINE = Border(bottom=Side(style="thin", color="D9DEE7"))
EURO, DATE = '€#,##0.00;-€#,##0.00;€0.00', "dd-mmm-yyyy"


def put(ws, row, col, value, fmt=None, bold=False):
    c = ws.cell(row, col, value)
    c.font = Font(name="Arial", size=10, bold=bold)
    if isinstance(value, str) and value.startswith("=") and ws.title not in ("Summary", "Clean Sales"):
        c.data_type = "s"  # source text must never run as a formula
    if fmt:
        c.number_format = fmt
    return c


def header(ws, row, names, col=1):
    for j, n in enumerate(names):
        c = ws.cell(row, col + j, n)
        c.font = Font(name="Arial", size=10, bold=True, color=WHITE)
        c.fill = HEAD_FILL
        c.alignment = Alignment(vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 22


def table(wb, title, names, data, widths, formats=None):
    ws = wb.create_sheet(title)
    header(ws, 1, names)
    for i, vals in enumerate(data, 2):
        for j, v in enumerate(vals, 1):
            c = put(ws, i, j, v, (formats or {}).get(j))
            c.border = LINE
    for j, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(names))}{max(len(data) + 1, 2)}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "1:1"
    return ws


def build_workbook(df, rows, dups, log, path):
    wb = Workbook()
    summary = wb.active
    summary.title = "Summary"
    n = len(rows) + 1

    cols = FIELDS + ["Status", "Review Notes", "Source Row"]
    data = []
    for i, r in enumerate(rows, 2):
        q, p, t = r["Quantity"], r["Unit Price"], r["Total"]
        total = f"=ROUND(F{i}*G{i},2)" if None not in (q, p, t) and abs(q * p - t) < 0.005 else t
        data.append([r[f] for f in FIELDS[:7]] + [total, r["Sales Rep"],
                    "Review" if r["issues"] else "OK", "; ".join(r["issues"]), r["src_row"]])
    ws = table(wb, "Clean Sales", cols, data, [12, 14, 13, 12, 29, 10, 12, 13, 11, 9, 52, 11],
               {2: DATE, 7: EURO, 8: EURO})
    for row in ws.iter_rows(min_row=2, max_row=n):
        if row[9].value == "Review":
            for c in row:
                c.fill = FLAG_FILL

    review = [[r["src_row"], r["Order ID"], "; ".join(r["issues"])] for r in rows if r["issues"]]
    table(wb, "Review Needed", ["Source Row", "Order ID", "What to check"], review, [12, 13, 80])
    table(wb, "Duplicates Removed", ["Source Row", "Order ID", "Kept Source Row", "Type"], dups, [12, 13, 17, 34])
    table(wb, "Change Log", ["Source Row", "Order ID", "Field", "Before", "After", "Rule"], log,
          [12, 13, 13, 32, 32, 48])
    table(wb, "Original Data", FIELDS, df[FIELDS].values.tolist(), [12, 20, 13, 13, 30, 10, 15, 15, 11])

    s = summary
    s.sheet_view.showGridLines = False
    for col, w in zip("ABCDE", [34, 16, 18, 3, 3]):
        s.column_dimensions[col].width = w
    s["A1"] = "Sales Summary (fictional demonstration data)"
    s["A1"].font = Font(name="Arial", size=16, bold=True, color=NAVY)
    put(s, 2, 1, "Figures are formulas linked to the Clean Sales tab. Rows marked Review are kept out of confirmed sales.")
    status, total = f"'Clean Sales'!$J$2:$J${n}", f"'Clean Sales'!$H$2:$H${n}"
    product, dates = f"'Clean Sales'!$E$2:$E${n}", f"'Clean Sales'!$B$2:$B${n}"
    header(s, 4, ["Key figure", "Value"])
    kpis = [("Confirmed sales (OK rows)", f'=SUMIFS({total},{status},"OK")', EURO),
            ("Value on rows awaiting review", f'=SUMIFS({total},{status},"Review")', EURO),
            ("Confirmed orders", f'=COUNTIF({status},"OK")', "0"),
            ("Rows awaiting review", f'=COUNTIF({status},"Review")', "0"),
            ("Duplicate rows removed", f"=COUNTA('Duplicates Removed'!$A$2:$A${len(dups) + 2})", "0")]
    for i, (label, f, fmt) in enumerate(kpis, 5):
        put(s, i, 1, label).border = LINE
        put(s, i, 2, f, fmt, bold=True).border = LINE

    def block(start, title, keys, make, key_fmt=None):
        header(s, start, [title, "Confirmed sales", "Confirmed orders"])
        for i, k in enumerate(keys, start + 1):
            put(s, i, 1, k, key_fmt).alignment = Alignment(horizontal="left")
            amount, count = make(f"A{i}")
            put(s, i, 2, amount, EURO)
            put(s, i, 3, count, "0")
        end = start + len(keys)
        put(s, end + 1, 1, "Total", bold=True)
        put(s, end + 1, 2, f"=SUM(B{start + 1}:B{end})", EURO, True)
        put(s, end + 1, 3, f"=SUM(C{start + 1}:C{end})", "0", True)
        return end + 1

    end = block(11, "Product", list(ALIASES), lambda a: (
        f'=SUMIFS({total},{product},{a},{status},"OK")', f'=COUNTIFS({product},{a},{status},"OK")'))
    months = sorted({r["Order Date"].replace(day=1) for r in rows if r["Order Date"]})
    month_start = end + 2
    block(month_start, "Month", months, lambda a: (
        f'=SUMIFS({total},{dates},">="&{a},{dates},"<"&EDATE({a},1),{status},"OK")',
        f'=COUNTIFS({dates},">="&{a},{dates},"<"&EDATE({a},1),{status},"OK")'), "mmm yyyy")

    ch = BarChart()
    ch.title, ch.type, ch.legend = "Confirmed sales by month (€)", "col", None
    ch.add_data(Reference(s, min_col=2, min_row=month_start, max_row=month_start + len(months)), titles_from_data=True)
    ch.set_categories(Reference(s, min_col=1, min_row=month_start + 1, max_row=month_start + len(months)))
    ch.x_axis.number_format, ch.x_axis.delete, ch.y_axis.delete = "mmm", False, False
    ch.y_axis.number_format, ch.title.overlay, ch.roundedCorners = '€#,##0', False, False
    ch.series[0].graphicalProperties.solidFill = NAVY
    ch.width, ch.height = 17, 8
    s.add_chart(ch, "F4")
    s.page_setup.orientation = "landscape"
    s.sheet_properties.pageSetUpPr.fitToPage = True
    s.page_setup.fitToHeight = 1
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


# ---------- QC report ----------
def qc_report(df, rows, dups, log, path, source):
    rules = Counter(entry[5] for entry in log)
    missing = {f: int(df[f].str.strip().str.lower().isin(MISSING).sum()) for f in FIELDS}
    derived = Counter(e[2] for e in log if e[5].startswith("Calculated"))
    reasons = Counter()
    for r in rows:
        for issue in r["issues"]:
            reasons[re.sub(r"Total [\d.]+ does not.*", "Total does not match quantity x price", issue)] += 1
    ambiguous = 0
    for s in df["Order Date"]:
        m = re.fullmatch(r"(\d\d)[/.-](\d\d)[/.-](\d\d|\d{4})", s.strip())
        ambiguous += bool(m and int(m[1]) <= 12 and int(m[2]) <= 12 and m[1] != m[2])
    flagged = sum(bool(r["issues"]) for r in rows)

    def tbl(head, items):
        return [f"| {head[0]} | {head[1]} |", "|---|---:|"] + [f"| {k} | {v} |" for k, v in items]

    out = ["# Quality-Control Report", "", f"Source file: `{source}`. All data is fictional.", "",
           "## Row reconciliation", "",
           *tbl(("Measure", "Rows"), [("Rows received", len(df)), ("Duplicates removed", len(dups)),
                                      ("Rows in Clean Sales", len(rows)), ("of which OK", len(rows) - flagged),
                                      ("of which need review", flagged)]),
           "", "## Duplicates", "", *tbl(("Type", "Rows"), Counter(d[3] for d in dups).items()),
           "", "A row counts as a duplicate only if every field matches after cleaning.",
           "Rows that share an Order ID but differ are kept and flagged.",
           "", "## Changes made (individual cells, duplicate rows included)", "",
           *tbl(("Rule", "Cells"), rules.most_common()),
           "", "Every change is listed in the workbook's **Change Log** tab.",
           "", "## Missing values in the source", "",
           *tbl(("Field", "Blank or placeholder"), [(k, v) for k, v in missing.items() if v]),
           "", "Recovered by arithmetic on the same row: "
           + (", ".join(f"{v} x {k}" for k, v in derived.items()) or "none") + ". Nothing else was filled in.",
           "", "## Open items for the data owner", "", *tbl(("Reason", "Rows"), reasons.most_common()),
           "", "A row can have more than one reason. See the **Review Needed** tab.",
           "", "## Assumptions to confirm", "",
           f"- Numeric dates are read as **day/month/year**. {ambiguous} source dates would also be valid as month/day.",
           "- All amounts are euro. Any other currency symbol is rejected and flagged.",
           "- Product names are matched against a fixed list of variants; there is no fuzzy matching.", ""]
    path.write_text("\n".join(out), encoding="utf-8")


def run(source, outdir):
    df = pd.read_csv(source, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    absent = [f for f in FIELDS if f not in df.columns]
    if absent:
        raise SystemExit(f"Input is missing columns: {', '.join(absent)}")
    rows, dups, log = clean(df)
    build_workbook(df, rows, dups, log, outdir / "cleaned_sales.xlsx")
    qc_report(df, rows, dups, log, outdir / "QC_Report.md", source.name)
    print(f"{len(df)} rows in, {len(dups)} duplicates removed, {len(rows)} kept, "
          f"{sum(bool(r['issues']) for r in rows)} flagged for review")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, default=ROOT / "data/raw_sales_messy.csv")
    ap.add_argument("--outdir", type=Path, default=ROOT / "output")
    a = ap.parse_args()
    run(a.input, a.outdir)
