"""Generate a fictional, deliberately messy sales dataset (seeded, so repeatable).

Also writes tests/ground_truth.csv (the intended clean values). Only the tests read
that file; clean_sales.py never sees it.
"""
import argparse, csv, random
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PRODUCTS = {  # canonical name: (unit price EUR, messy spellings)
    "A4 Copy Paper (500 sheets)": (6.50, ["a4 copy paper", "A4 Paper 500", "COPY PAPER A4", "A4 copy-paper (500 sheets)"]),
    "Ergonomic Office Chair": (189.00, ["ergonomic chair", "Office Chair - Ergonomic", "ERGONOMIC OFFICE CHAIR", "Ergo Chair"]),
    "Standing Desk": (1249.00, ["standing desk", "Stand-up Desk", "STANDING  DESK", "Standing Desk "]),
    "Wireless Mouse": (24.99, ["wireless mouse", "Wireless-Mouse", "WIRELESS MOUSE", "Mouse (Wireless)"]),
    "LED Desk Lamp": (34.50, ["led desk lamp", "Desk Lamp LED", "LED Lamp", "Led Desk  Lamp"]),
    "Ballpoint Pens (Box of 50)": (12.75, ["ballpoint pens", "Ball Point Pens x50", "PENS BALLPOINT", "Ballpoint Pens (box of 50)"]),
}
FIELDS = ["Order ID", "Order Date", "Customer ID", "Region", "Product", "Quantity", "Unit Price", "Total", "Sales Rep"]


def messy_date(d, rng):
    # All numeric dates are day-first (Irish/EU convention).
    return rng.choice([
        d.isoformat(), d.strftime("%d/%m/%Y"), d.strftime("%d-%m-%Y"), d.strftime("%d.%m.%y"),
        f"{d.day} {d:%b %Y}", f"{d:%B} {d.day}, {d.year}", d.strftime("%Y/%m/%d"),
    ])


def messy_money(x, rng):
    en = f"{x:,.2f}"
    eu = en.translate(str.maketrans(",.", ".,"))
    return rng.choice([f"€{en}", f"€ {en}", f"EUR {x:.2f}", f"{en} EUR", f"{x:.2f}", f"{eu} €", f"€{eu}"])


def build(seed):
    rng = random.Random(seed)
    truth, raw = [], []
    for i in range(150):
        name = rng.choice(list(PRODUCTS))
        price = PRODUCTS[name][0]
        qty = rng.randint(1, 12)
        t = {"Order ID": f"ORD-{1001 + i}", "Order Date": date(2026, 1, 5) + timedelta(days=rng.randrange(300)),
             "Customer ID": f"CUST-{rng.randint(1, 40):03d}",
             "Region": rng.choice(["Leinster", "Munster", "Connacht", "Ulster"]),
             "Product": name, "Quantity": qty, "Unit Price": price, "Total": round(price * qty, 2),
             "Sales Rep": rng.choice(["Rep A", "Rep B", "Rep C", "Rep D"])}
        truth.append(t)
        r = dict(t)
        r["Order Date"] = messy_date(t["Order Date"], rng)
        r["Product"] = rng.choice([name, name] + PRODUCTS[name][1])
        r["Unit Price"] = messy_money(price, rng)
        r["Total"] = messy_money(t["Total"], rng)
        if rng.random() < 0.2:
            r["Region"] = rng.choice([t["Region"].upper(), t["Region"].lower(), f" {t['Region']} "])
        raw.append(r)

    # Inject problems into distinct rows.
    picks = iter(rng.sample(range(150), 40))
    for field, n in [("Region", 6), ("Sales Rep", 5), ("Total", 6), ("Unit Price", 5), ("Quantity", 5),
                     ("Order Date", 4), ("Customer ID", 3)]:
        for _ in range(n):
            raw[next(picks)][field] = rng.choice(["", "", "N/A", "-"])
    for _ in range(2):  # both price and total missing: cannot be recovered
        i = next(picks)
        raw[i]["Unit Price"] = raw[i]["Total"] = ""
    wrong_total = set()
    for _ in range(3):  # total does not equal quantity x price
        i = next(picks)
        wrong_total.add(i)
        raw[i]["Total"] = messy_money(truth[i]["Total"] + 10, rng)

    untouched = [i for i in range(150) if i not in wrong_total and all(raw[i][f] not in ("", "N/A", "-") for f in FIELDS)]
    chosen = rng.sample(untouched, 16)
    extra = [dict(raw[i]) for i in chosen[:8]]                       # exact copies
    for i in chosen[8:14]:                                           # same order, typed differently
        t = truth[i]
        extra.append({**raw[i], "Order Date": messy_date(t["Order Date"], rng),
                      "Product": rng.choice(PRODUCTS[t["Product"]][1]),
                      "Unit Price": messy_money(t["Unit Price"], rng), "Total": messy_money(t["Total"], rng)})
    for i in chosen[14:]:                                            # same ID, conflicting quantity
        t = truth[i]
        q = t["Quantity"] + 1
        extra.append({**raw[i], "Quantity": q, "Total": messy_money(round(q * t["Unit Price"], 2), rng)})
    for r in extra:
        raw.insert(rng.randrange(len(raw) + 1), r)
    return raw, truth


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--raw", type=Path, default=ROOT / "data/raw_sales_messy.csv")
    ap.add_argument("--truth", type=Path, default=ROOT / "tests/ground_truth.csv")
    a = ap.parse_args()
    raw, truth = build(a.seed)
    write(a.raw, raw)
    write(a.truth, truth)
    print(f"Wrote {len(raw)} messy rows to {a.raw}")
