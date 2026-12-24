"""Create a fictional five-page invoice report with deliberate problems (seeded).

Also writes tests/ground_truth.json. Only the tests read it; convert.py never does.
"""
import argparse, json, random
from datetime import date, timedelta
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import CondPageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parent
CUSTOMERS = ["Bramblewick Demo Supplies Ltd", "Quillfen Sample Studios", "Marrowgate Test Traders",
             "Osterby Example Cafe", "Pellinor Mock Logistics", "Thistledown Fiction & Co"]
ITEMS = [("Printed flyers (pack of 250)", 45.00), ("Branded tote bag", 6.75), ("Window vinyl sticker", 18.50),
         ("Roll-up display banner", 89.00), ("Business cards (box of 500)", 32.00), ("A5 spiral notebook", 3.20),
         ("Design consultation (hour)", 55.00),
         ("Full-colour event programme, 24 pages, saddle stitched, with matte laminated cover", 2.85),
         ("Exhibition stand hire including delivery, assembly and collection", 1150.00)]
HEADS = ["Description", "Quantity", "Unit Price", "Total"]


def money(x):
    return f"€{x:,.2f}"


def build_data(seed):
    rng = random.Random(seed)
    invoices = []
    for i in range(20):
        lines = []
        for _ in range(rng.randint(3, 7)):
            desc, price = rng.choice(ITEMS)
            qty = rng.randint(1, 20)
            lines.append({"description": desc, "quantity": qty, "unit_price": price, "total": round(qty * price, 2)})
        invoices.append({"number": f"INV-2026-{i + 1:03d}",
                         "date": (date(2026, 1, 8) + timedelta(days=i * 14 + rng.randrange(10))).isoformat(),
                         "customer": rng.choice(CUSTOMERS), "lines": lines,
                         "total": round(sum(x["total"] for x in lines), 2)})
    return invoices


def plant_problems(invoices, seed):
    """Return {(invoice, line, field): printed text} overrides, on distinct lines."""
    rng = random.Random(seed + 1)
    spots = rng.sample([(i, j) for i, inv in enumerate(invoices) for j in range(len(inv["lines"]))], 6)
    planted = {}
    for (i, j), (field, text) in zip(spots, [("quantity", ""), ("unit_price", ""), ("total", ""),
                                             ("unit_price", "TBC"), ("quantity", "?"), ("total", None)]):
        if text is None:  # printed line total is wrong by EUR 10
            text = money(invoices[i]["lines"][j]["total"] + 10)
            field = "wrong_total"
        planted[(i, j, field)] = text
    no_date, no_customer = rng.sample(range(20), 2)
    planted[(no_date, None, "date")] = ""
    planted[(no_customer, None, "customer")] = ""
    return planted


def build_pdf(invoices, planted, path, spacing):
    styles = getSampleStyleSheet()
    cell = styles["BodyText"]
    cell.fontSize, cell.leading = 9, 11
    story = [Paragraph("Invoice Report 2026", styles["Title"]),
             Paragraph("Hollowmere Print Works (fictional business). All names and figures are invented.", cell),
             Spacer(1, 10)]
    for i, inv in enumerate(invoices):
        when = planted.get((i, None, "date"), date.fromisoformat(inv["date"]).strftime("%d %b %Y"))
        who = planted.get((i, None, "customer"), inv["customer"]).replace("&", "&amp;")
        rows = [HEADS]
        for j, ln in enumerate(inv["lines"]):
            total = planted.get((i, j, "wrong_total"), planted.get((i, j, "total"), money(ln["total"])))
            rows.append([Paragraph(ln["description"], cell),
                         planted.get((i, j, "quantity"), str(ln["quantity"])),
                         planted.get((i, j, "unit_price"), money(ln["unit_price"])), total])
        rows.append(["Invoice total", "", "", money(inv["total"])])
        t = Table(rows, colWidths=[270, 60, 80, 90], repeatRows=1)
        t.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#8A94A6")), ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DCE3EE")), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"), ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
        story += [CondPageBreak(75), Paragraph(
            f"<b>Invoice:</b> {inv['number']} &nbsp;&nbsp; <b>Date:</b> {when} &nbsp;&nbsp; <b>Customer:</b> {who}", cell),
            Spacer(1, 4), t, Spacer(1, spacing)]
    grand = round(sum(v["total"] for v in invoices), 2)
    story.append(Paragraph(f"<b>Report grand total:</b> {money(grand)}", cell))

    def footer(c, doc):
        c.setFont("Helvetica", 8)
        c.drawRightString(A4[0] - 45, 25, f"Fictional demonstration document - page {doc.page}")

    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=45, rightMargin=45, topMargin=40, bottomMargin=40,
                            title="Fictional Invoice Report", invariant=1)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return doc.page


def create(seed, pdf, truth):
    invoices = build_data(seed)
    planted = plant_problems(invoices, seed)
    pdf.parent.mkdir(parents=True, exist_ok=True)
    for spacing in (14, 20, 8, 26, 32, 4, 38):  # adjust gaps until the report is exactly five pages
        if build_pdf(invoices, planted, pdf, spacing) == 5:
            break
    else:
        raise SystemExit("Could not lay the report out on five pages; try another seed")
    truth.write_text(json.dumps({"invoices": invoices,
                                 "planted": [[*k, v] for k, v in planted.items()]}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--pdf", type=Path, default=ROOT / "input/invoice_report.pdf")
    ap.add_argument("--truth", type=Path, default=ROOT / "tests/ground_truth.json")
    a = ap.parse_args()
    create(a.seed, a.pdf, a.truth)
    print(f"Wrote {a.pdf}")
