# Extraction Report

Source: `invoice_report.pdf` (fictional data)

- Pages read: 5
- Invoices found: 20
- Line items extracted: 101
- Sum of extracted line totals: €139,687.70
- Sum of printed invoice totals: €139,677.70
- Grand total printed in PDF: €139,677.70

## Uncertain or missing values (9)

| Page | Invoice | Line | Field | Printed | Problem | What was done |
|---|---|---|---|---|---|---|
| 1 | INV-2026-002 | 2 | Quantity | (blank) | Missing or unreadable | Calculated as 3 from the other two values: confirm |
| 1 | INV-2026-004 | 4 | Quantity | ? | Missing or unreadable | Calculated as 13 from the other two values: confirm |
| 1 | INV-2026-004 |  | Customer | (blank) | Missing | Left blank |
| 2 | INV-2026-007 | 5 | Unit Price | (blank) | Missing or unreadable | Calculated as 6.75 from the other two values: confirm |
| 3 | INV-2026-011 | 6 | Total | €29.20 | Quantity x price is 19.20 | Kept as printed |
| 3 | INV-2026-011 |  | Invoice total | €12,913.20 | Lines add to 12923.20 | Kept as printed |
| 3 | INV-2026-012 |  | Date | (blank) | Missing or unreadable | Left blank |
| 5 | INV-2026-018 | 1 | Total | (blank) | Missing or unreadable | Calculated as 54.00 from the other two values: confirm |
| 5 | INV-2026-020 | 1 | Unit Price | TBC | Missing or unreadable | Calculated as 55.00 from the other two values: confirm |

Calculated values are inferences. Confirm them against the original records.
