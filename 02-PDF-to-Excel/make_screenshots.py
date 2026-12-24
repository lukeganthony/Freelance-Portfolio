"""Render images of the PDF pages and workbook tabs (needs LibreOffice and pdftoppm).

The workbook images are LibreOffice renderings, not captures of Microsoft Excel.
"""
import shutil, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "screenshots"


def render(pdf, folder, dpi):
    subprocess.run(["pdftoppm", "-r", str(dpi), "-png", str(pdf), str(folder / pdf.stem)], check=True)
    return [Image.open(p).convert("RGB") for p in sorted(folder.glob(pdf.stem + "-*.png"))]


def trim(img, pad=20):
    box = ImageChops.difference(img, Image.new("RGB", img.size, "white")).getbbox()
    cut = img.crop(box)
    out = Image.new("RGB", (cut.width + 2 * pad, cut.height + 2 * pad), "white")
    out.paste(cut, (pad, pad))
    return out


def main():
    OUT.mkdir(exist_ok=True)
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if not office or not shutil.which("pdftoppm"):
        raise SystemExit("Install LibreOffice and Poppler (pdftoppm) to make screenshots.")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        pages = render(ROOT / "input/invoice_report.pdf", tmp, 70)
        w, h = pages[0].size
        sheet = Image.new("RGB", (3 * w + 48, 2 * h + 36), "#8A94A6")
        for i, page in enumerate(pages):
            sheet.paste(page, (12 + i % 3 * (w + 12), 12 + i // 3 * (h + 12)))
        sheet.save(OUT / "original_pdf.png")

        subprocess.run([office, "--headless", "--convert-to", "pdf", "--outdir", str(tmp),
                        str(ROOT / "output/invoices.xlsx")], check=True, capture_output=True)
        sheets = render(tmp / "invoices.pdf", tmp, 130)
        # Page order follows tab order: Summary, Line Items (several pages), Invoices, Issues.
        picks = {"excel_summary": ("Summary tab", sheets[0]), "excel_line_items": ("Line Items tab (first page)", sheets[1]),
                 "excel_invoices": ("Invoices tab", sheets[-2]), "excel_issues": ("Issues tab", sheets[-1])}
        try:
            font = ImageFont.truetype("LiberationSans-Bold.ttf", 24)
        except OSError:
            font = ImageFont.load_default(24)
        for name, (title, img) in picks.items():
            body = trim(img)
            framed = Image.new("RGB", (max(body.width, 620), body.height + 46), "white")
            ImageDraw.Draw(framed).text((20, 12), f"{title} - fictional data", font=font, fill="#1F3A5F")
            framed.paste(body, (0, 46))
            framed.save(OUT / f"{name}.png")
    print("Saved screenshots to", OUT)


if __name__ == "__main__":
    main()
