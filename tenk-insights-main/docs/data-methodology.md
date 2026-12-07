# Data and analysis methodology

## Dataset structure

`data/financial_data.csv` contains one row per company and fiscal year (nine rows total). The companion `data/financial_data.xlsx` presents the same records in a readable workbook with source links and a Read Me tab.

| Field | Meaning |
|---|---|
| `company`, `ticker` | Issuer name and trading symbol |
| `fiscal_year`, `fiscal_year_end` | Company's fiscal-year label and exact period-end date |
| `total_revenue_usd_millions` | Annual revenue / net sales in USD millions |
| `net_income_usd_millions` | Annual net income in USD millions |
| `total_assets_usd_millions` | Total assets at year end in USD millions |
| `total_liabilities_usd_millions` | Total liabilities at year end in USD millions |
| `operating_cash_flow_usd_millions` | Net cash provided by / generated from operating activities in USD millions |
| `sec_10k_url`, `source_note` | Filing source and comparative-period context |

## Extraction and normalization choices

- Figures are represented as numbers without currency symbols or thousands separators so Python can calculate with them directly.
- Company labels, fiscal-year dates, and units are kept explicit.
- Revenue is called “net sales” in Apple's filing; for the cross-company schema it is stored as `total_revenue` while preserving the reporting company's value.
- Operating cash flow uses each filing's reported cash from operations line.
- Assets and liabilities are balance-sheet values at year end. They should not be described as a sum across the year.
- For fiscal years whose 10-K is provided comparatively in a later filing, `source_note` explains that relationship. All links point to SEC EDGAR.

## Limits

The dataset is intentionally small and static. It is appropriate for demonstrating retrieval and descriptive trends, not for investment decisions, valuation, forecasting, or representing current financial conditions. The model omits segments, non-GAAP measures, restatements, and many filing footnotes.
