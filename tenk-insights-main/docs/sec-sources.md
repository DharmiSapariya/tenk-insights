# SEC filing sources

All company figures in `data/financial_data.csv` are taken from consolidated financial statements in the companies' annual reports on Form 10-K. Amounts are USD millions. The data is not a live market feed.

| Company | Fiscal period | SEC filing |
|---|---:|---|
| Microsoft | FY2024 | [Form 10-K](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm) |
| Microsoft | FY2025 | [Form 10-K](https://www.sec.gov/Archives/edgar/data/789019/000095017025100235/msft-20250630.htm) |
| Tesla | FY2024 | [Form 10-K](https://www.sec.gov/Archives/edgar/data/1318605/000162828025003063/tsla-20241231.htm) |
| Tesla | FY2025 | [Form 10-K](https://www.sec.gov/Archives/edgar/data/1318605/000162828026003952/tsla-20251231.htm) |
| Apple | FY2024 | [Form 10-K](https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm) |
| Apple | FY2025 | [Form 10-K](https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm) |

Each row in the dataset has its own SEC URL and source note. When a filing presents a comparative three-year income and cash-flow statement but only two balance-sheet dates, the source note identifies comparative-period use; values for each fiscal year were cross-checked against the appropriate filing. The year-end dates are preserved to make non-calendar fiscal-year comparisons clear.
