# PDF Invoice Report to Excel (portfolio demonstration)

A five-page invoice report is converted into a checked Excel workbook.
**The business, customers and figures are all fictional.** This is not client work.

## Result on the included file

5 pages, 20 invoices and 101 line items extracted. 9 items are reported for checking:
a missing customer, a missing date, five blank or unreadable values calculated from the
rest of their line, one wrong line total, and the invoice total that disagrees because of it.

## Run it

```
pip install -r requirements.txt
python make_invoices.py      # recreates the fictional PDF (fixed seed)
python convert.py            # writes the workbook and report to output/
python tests/verify.py       # see "Testing" below
python make_screenshots.py   # needs LibreOffice and Poppler
```

For another file: `python convert.py --input my_report.pdf --outdir my_output`

## Files

| Path | Contents |
|---|---|
| `input/invoice_report.pdf` | Fictional source PDF |
| `output/invoices.xlsx` | Tabs: Summary, Line Items, Invoices, Issues |
| `output/extraction_report.md` | Missing and uncertain values |
| `screenshots/` | The PDF pages and the workbook tabs (rendered with LibreOffice) |
| `tests/` | Checks, known correct values and latest test output |

## How it works

1. pdfplumber finds each table by its ruled lines and reads the text headings around it.
2. A table with no heading is treated as the continuation of the previous invoice,
   so invoices that split across pages stay together.
3. A blank or unreadable quantity, price or total is calculated only when the other two give
   an exact answer, and is always reported. Wrong totals are kept as printed.
4. Each invoice's lines are compared with its printed total (Excel formulas), and the
   invoice totals are compared with the report's grand total.

## Limits

- Built for this layout: `Invoice: ... Date: ... Customer: ...` above a ruled table with
  the columns Description, Quantity, Unit Price, Total. Other layouts need code changes.
- Text-based PDFs only. Scans and photos need OCR, which is not included.
- Euro amounts only; no VAT or discounts.
- "Uncertain" means blank, unreadable or inconsistent. A wrong value that still adds up
  would not be detected.
- Line Items and Invoices hold extracted values. After correcting a line total, the invoice
  checks recalculate, but Status, Issues and the report update only when rerun.
- A workbook fresh from `convert.py` stores formulas without results. Excel calculates them
  on opening; some previewers show them as empty.

## Testing

`tests/verify.py` compares every extracted line with the data used to build the PDF and checks
the totals and reported issues. It reads calculated formula results, so open and save the
workbook in Excel or LibreOffice before running it. See `tests/test_results.txt`.
The workbook has not been tested in Microsoft Excel or Google Sheets.
