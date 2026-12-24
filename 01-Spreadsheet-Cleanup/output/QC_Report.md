# Quality-Control Report

Source file: `raw_sales_messy.csv`. All data is fictional.

## Row reconciliation

| Measure | Rows |
|---|---:|
| Rows received | 166 |
| Duplicates removed | 14 |
| Rows in Clean Sales | 152 |
| of which OK | 125 |
| of which need review | 27 |

## Duplicates

| Type | Rows |
|---|---:|
| Same values, typed differently | 6 |
| Exact copy | 8 |

A row counts as a duplicate only if every field matches after cleaning.
Rows that share an Order ID but differ are kept and flagged.

## Changes made (individual cells, duplicate rows included)

| Rule | Cells |
|---|---:|
| Currency converted to a number | 268 |
| Date standardised | 142 |
| Product name standardised | 107 |
| Text tidied | 31 |
| Calculated from the other two values on this row | 16 |
| Placeholder or unreadable value cleared | 16 |

Every change is listed in the workbook's **Change Log** tab.

## Missing values in the source

| Field | Blank or placeholder |
|---|---:|
| Order Date | 4 |
| Customer ID | 3 |
| Region | 6 |
| Quantity | 5 |
| Unit Price | 7 |
| Total | 8 |
| Sales Rep | 5 |

Recovered by arithmetic on the same row: 6 x Total, 5 x Unit Price, 5 x Quantity. Nothing else was filled in.

## Open items for the data owner

| Reason | Rows |
|---|---:|
| Region missing | 6 |
| Sales Rep missing | 5 |
| Order Date missing | 4 |
| Order ID appears with conflicting values | 4 |
| Customer ID missing | 3 |
| Total does not match quantity x price | 3 |
| Unit Price missing | 2 |
| Total missing | 2 |

A row can have more than one reason. See the **Review Needed** tab.

## Assumptions to confirm

- Numeric dates are read as **day/month/year**. 26 source dates would also be valid as month/day.
- All amounts are euro. Any other currency symbol is rejected and flagged.
- Product names are matched against a fixed list of variants; there is no fuzzy matching.
