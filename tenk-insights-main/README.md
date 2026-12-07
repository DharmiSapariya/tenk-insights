<p align="center">
  <img src="assets/banner.svg" alt="Tenk Insights: annual-report figures, side by side" width="100%">
</p>

<p align="center">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-14253D?logo=python&logoColor=white">
  <img alt="Streamlit" src="https://img.shields.io/badge/Streamlit-dashboard-14253D?logo=streamlit&logoColor=white">
  <img alt="pandas" src="https://img.shields.io/badge/pandas-analysis-14253D?logo=pandas&logoColor=white">
</p>

Tenk Insights puts the annual reports of Microsoft, Tesla and Apple next to each other. Five figures per company per
year (revenue, net income, operating cash flow, total assets, total liabilities) come from their 10-K filings for
FY2023 to FY2025. You can read them in a Streamlit dashboard, or ask a question in plain English and get an answer
that shows the SEC filing behind every number.

It began as the second half of the BCG X GenAI job simulation on Forage, where the task was a small financial
chatbot, and I kept building on it. The chatbot is rule-based on purpose. It does not use a language model, so each
answer can be traced to a row in a CSV and a formula you can read.

## Why it exists

Revenue alone hides things. In FY2025 Apple's net income rose 19.5% while its operating cash flow fell 5.7%. Tesla's
net income fell 46.1% on a 2.9% drop in revenue. Putting the measures side by side, with the fiscal year-end date
and the filing link attached to each figure, makes that kind of gap easy to see. The data can show that a gap
exists. It cannot say why, and the chatbot tells you so and points to the filing, where the management discussion
explains the year.

## What's in it

- A dashboard with an overview of the chosen year, trend lines, year-over-year change, side-by-side bars, and a chart
  of net income against operating cash flow. Filters for company, measure and year.
- A chatbot that handles lookups, changes, comparisons, rankings, trends, compound growth and "what is X?" questions,
  and remembers context for follow-ups such as "And growth?".
- Three ratios worked out from the data: profit margin, liabilities-to-assets, and cash conversion.
- A source link on every figure, and a note whenever companies with different fiscal year-ends are shown together.
- Plain refusals for what the data cannot answer: forecasts, stock prices, why a number changed, missing years.
- One module, `finance.py`, that does all loading and calculation, so the dashboard, chatbot and tests agree.

## Screenshots

These are screenshots of the dashboard running locally on the bundled data.

<table>
  <tr>
    <td width="50%"><img src="assets/screenshots/overview.png" alt="Overview tab with FY2025 figures and changes for each company"><br><sub>Overview: one card per company, with the change from the previous year.</sub></td>
    <td width="50%"><img src="assets/screenshots/trends.png" alt="Trends tab with a revenue line chart and a year-over-year change chart"><br><sub>Trends: the chosen measure over time, then the change each year.</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="assets/screenshots/compare.png" alt="Compare tab with revenue bars and a net income versus operating cash flow chart"><br><sub>Compare: one year side by side, and net income against operating cash flow.</sub></td>
    <td width="50%"><img src="assets/screenshots/ask.png" alt="Ask tab showing the chatbot answering a question with a filing link"><br><sub>Ask: the chatbot inside the dashboard, using the same data.</sub></td>
  </tr>
</table>

## Run it

You need Python 3.10 or later. From the project folder (`tenk-insights`, or `tenk-insights-main` if you downloaded the
zip):

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run dashboard.py
```

The chatbot needs nothing beyond the standard library, so it runs without the install above:

```sh
python3 app.py
python3 app.py --ask "How did Tesla net income change in 2025?"
```

For the analysis notebook, install its own requirements and open it from the project folder:

```sh
python -m pip install -r requirements-notebook.txt
jupyter notebook notebooks/financial_analysis.ipynb
```

## Asking questions

Output below is from the real chatbot, with the SEC links shortened.

```text
You: What was Microsoft's revenue in FY2024?
Bot: Microsoft's total revenue for FY2024 (fiscal year ended 2024-06-30) was $245,122 million (about $245.1 billion). Source: https://www.sec.gov/…/msft-20250630.htm

You: And growth?
Bot: Microsoft's total revenue increased by 15.7%, from $211,915 million in FY2023 to $245,122 million in FY2024. Sources: https://www.sec.gov/…/msft-20240630.htm | https://www.sec.gov/…/msft-20250630.htm

You: Did Apple's cash from operations rise with earnings in FY2025?
Bot: Apple's operating cash flow decreased by 5.7%, from $118,254 million in FY2024 to $111,482 million in FY2025.
     Apple's net income increased by 19.5%, from $93,736 million in FY2024 to $112,010 million in FY2025.
     Source: https://www.sec.gov/…/aapl-20250927.htm

You: Which company had the highest profit margin?
Bot: FY2025 Profit margin, highest first: Microsoft: 36.1%; Apple: 26.9%; Tesla: 4.1%.
     Note: fiscal years end on different dates (Microsoft 2025-06-30, Tesla 2025-12-31, Apple 2025-09-27).
     Sources: https://www.sec.gov/…/msft-20250630.htm | https://www.sec.gov/…/tsla-20251231.htm | https://www.sec.gov/…/aapl-20250927.htm

You: Tesla gross profit 2025
Bot: That measure is not in the dataset. The dataset covers Microsoft, Tesla, and Apple for FY2023 to FY2025: revenue, net income, operating cash flow, total assets, total liabilities and three ratios.
```

Other things it understands: "Compare Apple and Tesla net income and revenue 2025", "Show Tesla net income trend",
"Apple revenue growth from 2023 to 2025", "Apple revenue CAGR", "how about Apple", "What is cash conversion?".
"Latest" or "last year" means the most recent fiscal year in the data. Type `help` for more, or read the
[chatbot design notes](docs/chatbot-design.md).

## How it fits together

```mermaid
flowchart LR
    F[SEC Form 10-K filings] --> C[(data/financial_data.csv)]
    C --> M["finance.py<br/>load, validate, calculate"]
    M --> B["financial_chatbot.py<br/>rule-based answers"]
    M --> D["dashboard.py<br/>Streamlit charts"]
    B --> D
    B --> A["app.py<br/>command line"]
    C --> N["notebook<br/>pandas analysis"]
```

The Mermaid source for this and two other diagrams (the question flow and the data flow) is in
[`assets/diagrams`](assets/diagrams).

## How the numbers are worked out

| What | How | Notes |
|---|---|---|
| Change between years | (new / old − 1) × 100 | Not given when the older value is zero, negative or missing |
| Ratio change | new − old | In percentage points for margins, in "x" for cash conversion |
| Compound growth | (last / first)^(1 / years) − 1 | Needs two positive values |
| Profit margin | net income / total revenue × 100 | |
| Liabilities-to-assets | total liabilities / total assets × 100 | A simple balance-sheet comparison, not a credit view |
| Cash conversion | operating cash flow / net income | Near 1.0x means profit was backed by similar cash |

Revenue, net income and operating cash flow cover a fiscal year. Assets and liabilities are balances on the last day
of it. "FY2025" is each company's own fiscal year: Microsoft ends in June, Apple in September and Tesla in December,
so a side-by-side comparison is not the same calendar months. A blank cell in the CSV is treated as missing, never as
zero.

## The data

`data/financial_data.csv` holds nine rows, one per company and fiscal year. Each row has the fiscal year-end date,
the five figures in USD millions, the SEC filing URL and a note on which filing it came from. The same figures are in
a formatted workbook, [`data/financial_data.xlsx`](data/financial_data.xlsx). The figures were extracted by hand from
the filings; this repository holds the extracted values, not extraction code. Sources and extraction choices are in
[docs/sec-sources.md](docs/sec-sources.md) and [docs/data-methodology.md](docs/data-methodology.md), and the
pandas analysis is in the [notebook](notebooks/financial_analysis.ipynb) and [docs/results.md](docs/results.md).

## Project layout

```text
tenk-insights/
├── app.py                      command-line chatbot
├── dashboard.py                Streamlit dashboard
├── financial_chatbot.py        question parsing and answers
├── finance.py                  loading, validation and calculations
├── requirements.txt            dashboard dependencies
├── requirements-notebook.txt   notebook dependencies
├── .streamlit/config.toml      dashboard colours and fonts
├── data/                       the CSV and the formatted workbook
├── notebooks/                  pandas analysis
├── tests/                      test_financial_chatbot, test_finance, test_chatbot_cases, test_dashboard
├── docs/                       design notes, methodology, sources, results
├── results/                    captured test run and demo session
├── assets/                     banner, screenshots, Mermaid diagrams
└── certificate/                BCG X simulation certificate
```

## Tests

```sh
python3 -m unittest discover -s tests -v
```

There are 87 tests and all of them pass in a fresh virtual environment built from `requirements.txt`. The log of that
run is in [results/test-results.txt](results/test-results.txt). Without Streamlit installed, the 7 dashboard tests
are skipped and the other 80 still run.

| File | Tests | What it covers |
|---|---:|---|
| `test_financial_chatbot.py` | 12 | The original chatbot checks: lookups, change, comparison, follow-ups, clarifying questions |
| `test_finance.py` | 21 | Loading and validation, the calculations, and consistency checks on the bundled CSV |
| `test_chatbot_cases.py` | 47 | Multi-part questions, rankings, ratios, follow-ups, refusals, zero and negative bases, blank cells |
| `test_dashboard.py` | 7 | Runs the dashboard headlessly: cards, filters, every measure, and the chat |

One of the tests reads the CSV independently and checks the chatbot against every figure in it, and another checks
that any "$N million" figure in an answer exists in the data. The tests show the code reads the file correctly.
They cannot show that the file matches the filings; that comparison needs the linked 10-Ks.

## Limitations

- It is a small, static dataset: three companies, three years, five figures each. It is for learning and demonstration,
  not for investment decisions.
- The chatbot recognises a fixed vocabulary. Typos, unusual phrasing and open-ended analytical questions will get
  "I couldn't match that question".
- The figures were entered by hand. The dataset does not record whether each net income figure includes
  non-controlling interests.
- Segments, non-GAAP measures, restatements and footnotes are not included.
- Fiscal years are not aligned to the calendar, so cross-company comparisons are approximate.

Ideas for what to do next are in [docs/next-steps.md](docs/next-steps.md).

## Background

This project grew out of the BCG X GenAI Job Simulation on Forage, completed on December 6, 2026. The
[certificate](certificate/BCG-X-GenAI-Job-Simulation-Certificate.pdf) is in the repository, and
[docs/learning-notes.md](docs/learning-notes.md) has notes from the simulation.
