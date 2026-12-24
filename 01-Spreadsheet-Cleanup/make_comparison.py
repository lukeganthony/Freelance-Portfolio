"""Draw portfolio/before_after.png from the real input CSV and the cleaned workbook."""
import csv
from pathlib import Path
from openpyxl import load_workbook
from PIL import Image, ImageDraw, ImageFont, features

ROOT = Path(__file__).resolve().parent
NAVY, RED, GREEN, GREY, INK = "#1F3A5F", "#FDE2E1", "#E3F4E8", "#5B6575", "#1C2430"


def font(size, bold=False):
    for name in (["arialbd.ttf", "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"] if bold
                 else ["arial.ttf", "LiberationSans-Regular.ttf", "DejaVuSans.ttf"]):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def sheet_rows(wb, name):
    it = wb[name].iter_rows(values_only=True)
    head = next(it)
    return [dict(zip(head, r)) for r in it]


raw = list(csv.DictReader(open(ROOT / "data/raw_sales_messy.csv", encoding="utf-8")))
wb = load_workbook(ROOT / "output/cleaned_sales.xlsx")
clean, dups = sheet_rows(wb, "Clean Sales"), sheet_rows(wb, "Duplicates Removed")


def messiness(r):
    line = raw[r["Source Row"] - 2]
    return (line["Product"] != r["Product"]) + (not line["Order Date"][:4].isdigit()) + ("€" in line["Total"])


# Show a duplicate pair, then a few of the messiest rows.
d = next(d for d in dups if d["Type"] != "Exact copy")
by_source = {r["Source Row"]: r for r in clean}
kept = by_source[d["Kept Source Row"]]
others = sorted((r for r in clean if r is not kept), key=lambda r: (-messiness(r), r["Source Row"]))
flag = next(r for r in clean if r["Review Notes"] and "missing" in r["Review Notes"])
picked = [r for r in others if r["Status"] == "OK"][:6] + [flag]

cols = [("Order ID", 130), ("Order Date", 200), ("Product", 350), ("Unit Price", 160), ("Total", 160)]
before = [(raw[kept["Source Row"] - 2], RED), (raw[d["Source Row"] - 2], RED)]
before += [(raw[r["Source Row"] - 2], None) for r in picked]


def shown(r):
    total = r["Total"]
    if isinstance(total, str):
        total = r["Quantity"] * r["Unit Price"]
    money = lambda v: "" if v is None else f"€{v:,.2f}"
    return {"Order ID": r["Order ID"], "Order Date": r["Order Date"].strftime("%d-%b-%Y") if r["Order Date"] else "",
            "Product": r["Product"], "Unit Price": money(r["Unit Price"]), "Total": money(total)}


after = [(shown(kept), GREEN)] + [(shown(r), "#FFF2CC" if r["Status"] == "Review" else None) for r in picked]

W, H = 1200, 1220
img = Image.new("RGB", (W, H), "white")
g = ImageDraw.Draw(img)
g.rectangle([0, 0, W, 130], fill=NAVY)
g.text((100, 30), "Sales spreadsheet cleanup", font=font(40, True), fill="white")
g.text((100, 85), "Demonstration project using fictional data", font=font(22), fill="#C9D5E6")

stats = [(len(raw), "rows received"), (len(dups), "duplicates removed"), (len(clean), "rows kept"),
         (sum(r["Status"] == "Review" for r in clean), "flagged for review")]
for i, (n, label) in enumerate(stats):
    x = 100 + i * 260
    g.text((x, 150), str(n), font=font(46, True), fill=NAVY)
    g.text((x, 208), label, font=font(20), fill=GREY)


def table(y, title, rows):
    g.text((100, y), title, font=font(26, True), fill=INK)
    y += 45
    g.rectangle([100, y, 100 + sum(w for _, w in cols), y + 38], fill=NAVY)
    x = 100
    for name, w in cols:
        g.text((x + 10, y + 9), name, font=font(18, True), fill="white")
        x += w
    y += 38
    for rec, fill in rows:
        if fill:
            g.rectangle([100, y, 1100, y + 37], fill=fill)
        x = 100
        for name, w in cols:
            g.text((x + 10, y + 9), rec[name] or "(blank)", font=font(18), fill=INK)
            x += w
        g.line([100, y + 37, 1100, y + 37], fill="#D9DEE7")
        y += 38
    return y


y = table(260, "Before: raw export (sample rows)", before)
g.text((100, y + 8), "Red: the same order entered twice, typed differently", font=font(17), fill=GREY)
y = table(y + 55, "After: cleaned workbook (same orders)", after)
g.text((100, y + 8), "Green: duplicate merged    Yellow: missing data flagged, not invented",
       font=font(17), fill=GREY)
img = img.crop((0, 0, W, y + 60))
out = ROOT / "portfolio/before_after.png"
out.parent.mkdir(exist_ok=True)
img.save(out)
print(out, img.size)
