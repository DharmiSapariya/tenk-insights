# Chatbot design notes

The chatbot is rule-based. It turns a question into a company, a measure and a fiscal year by matching known
phrases, then reads or calculates the answer from `data/financial_data.csv`. All calculations live in
`finance.py`, which the dashboard also uses, so the two cannot disagree.

## What it understands

| Intent | Example | What comes back |
|---|---|---|
| Lookup | "What was Apple's net income in 2025?" | The value, the fiscal year-end date and the filing link |
| Several measures | "Apple net income vs operating cash flow 2025" | One line per measure |
| Change | "How did Tesla net income change in 2025?" | Percentage change and both values. Ratios use percentage points |
| Span | "Apple revenue growth from 2023 to 2025" | Change across the two years named |
| Compound growth | "Apple revenue CAGR" | Annual rate over the years in the data |
| Comparison | "Did Microsoft's profit grow more than Apple's?" | Both companies, which is higher, and a note that fiscal years end on different dates |
| Ranking | "Which company had the highest profit margin?" | All companies ordered |
| History | "Show Tesla net income trend" | Every fiscal year for the company |
| Ratios | "Microsoft cash conversion 2025" | Profit margin, liabilities-to-assets, operating cash flow / net income |
| Definition | "What is operating cash flow?" | A plain-language definition, and the formula for ratios |
| Follow-up | "And growth?", "how about Apple", "what about 2024" | Reuses the last companies, year and measures |

## Matching rules

- Phrases are matched on word boundaries. When two overlap the longer one wins, so "net income" is not also read
  as "income" and "profit margin" is not also read as "profit".
- Several companies or several measures in one question are all answered. Nothing is dropped silently.
- "Latest", "last year" and "most recent" mean the latest fiscal year in the data. "Growth", "change", "rose" and
  similar words ask for a change. Years can be written 2025, FY2025 or FY25.
- Naming two companies is a comparison even without the word "compare". Asking to rank or compare without naming
  companies uses all of them.

## What it will not answer

- Why a number changed. It says so and links the filing, where the management discussion explains results.
- Forecasts, stock prices, valuation, and measures that are not in the data (gross profit, free cash flow, EPS,
  debt). The reply names the problem and lists what the dataset does cover.
- Years outside the data. It lists the years it has.
- A percentage change from a zero or negative base. It shows the two values and says why there is no percentage.

## Answer contract

1. Every number comes from a row in the CSV or a calculation in `finance.py`.
2. Every answer that uses data ends with the SEC filing link or links for the rows it used.
3. When companies with different fiscal year-ends are shown together, the answer says so.
4. A blank cell is reported as missing, never treated as zero.

## State

A small dictionary holds `companies`, `year` and `measures`. Only successful answers update it, so a failed
question does not change the context. Ranking questions do not overwrite the remembered company. `reset` clears it,
and it is not saved between sessions.

## Trust

The chatbot reads a local CSV. It makes no network requests and never runs user text as code. The filing URLs are
display-only. The CSV itself is trusted input; a production version would need validated ingestion, versioning and
provenance.
