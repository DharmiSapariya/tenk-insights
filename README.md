# Tenk Insights

### Financial data, made explorable

A small, source-linked financial analysis project and rule-based chatbot built as a hands-on capstone after completing the **BCG X GenAI Job Simulation on Forage**. It turns three years of Microsoft, Tesla, and Apple 10-K figures into repeatable pandas analysis and approachable conversational answers.

> **Prototype, not production advice.** This project uses a fixed nine-row dataset and deterministic Python rules. It does not call an LLM, connect to live markets, or provide investment recommendations.

---

## Start here

```bash
python app.py
```

Example session:

```text
Tenk Insights | financial chatbot prototype
Ask a question, type 'help' for examples, or 'quit' to exit.
You: How did Tesla net income change in 2025?
Bot: Tesla's net income decreased by 46.1% from FY2024 ($7,153 million ($7.15 billion)) to FY2025 ($3,855 million ($3.86 billion)). Source: https://www.sec.gov/Archives/edgar/data/1318605/000162828026003952/tsla-20251231.htm
You: And revenue?
Bot: Tesla's total revenue for FY2025 (fiscal year ended 2025-12-31) was $94,827 million ($94.83 billion). Source: https://www.sec.gov/Archives/edgar/data/1318605/000162828026003952/tsla-20251231.htm
You: quit
Bot: Goodbye.
```

The second question demonstrates short-term context: the bot carries forward the last company and year. To start fresh, restart the process.

## What's inside

| Area | What you'll find |
|---|---|
| [Financial dataset](data/financial_data.csv) | Clean CSV with nine company-year rows, fiscal year dates, and SEC filing links |
| [Excel workbook](data/financial_data.xlsx) | Readable Task 1 workbook with source notes |
| [Analysis notebook](notebooks/financial_analysis.ipynb) | Executed pandas analysis with saved tables and findings |
| [Chatbot](financial_chatbot.py) | Rule-based lookups, comparisons, growth calculations, context, and clarification prompts |
| [Learning notes](docs/learning-notes.md) | Concepts from extraction through conversational retrieval |
| [Data methodology](docs/data-methodology.md) | Fields, units, period definitions, and source decisions |
| [Chatbot design](docs/chatbot-design.md) | Intents, answer contract, context, and trust boundaries |
| [Results](docs/results.md) | Trend observations and validation summary |
| [SEC sources](docs/sec-sources.md) | Direct EDGAR filing register |
| [Certificate](certificate/BCG-X-GenAI-Job-Simulation-Certificate.pdf) | Completion certificate, included at the end of this README |

## Run locally

Requires Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python app.py
```

Ask questions like:

- `What was Microsoft's revenue in 2025?`
- `How did Tesla net income change in 2025?`
- `Compare Apple and Microsoft revenue in 2025`
- `And operating cash flow?` (after a successful company question)
- `help`

Supported measures: revenue, net income, operating cash flow, total assets, and total liabilities. The bot can look up a single company-year, calculate a year-over-year change, compare two companies for one metric, and handle a small contextual follow-up.

Run a custom CSV:

```bash
python app.py --data path/to/financial_data.csv
```

The input must use the project CSV's column names. The data is bundled, so no network access is needed for chatbot answers.

## Analysis notebook

Launch Jupyter from the repository root so the relative data path works:

```bash
jupyter notebook notebooks/financial_analysis.ipynb
```

The notebook includes saved outputs. It calculates year-over-year changes, two-year CAGR, latest-year profit margin, liabilities-to-assets ratio, and a compact comparison table. The summary distinguishes annual flows from year-end balance-sheet snapshots.

## Test the project

```bash
python -m unittest discover -s tests -v
```

The captured run is saved in [results/test-results.txt](results/test-results.txt). The tests check metric lookup, year selection, growth arithmetic, comparisons, conversational context, help, and graceful handling of incomplete or unsupported questions.

## How the pieces fit

```mermaid
flowchart LR
    SEC[SEC 10-K filings] -->|manual extraction and cross-check| DATA[data/financial_data.csv]
    DATA --> ANALYSIS[pandas notebook]
    DATA --> BOT[rule-based chatbot]
    USER[User question] --> PARSE[Recognize company, year, measure, intent]
    PARSE --> BOT
    BOT --> LOOKUP[Retrieve row or compare rows]
    LOOKUP --> CALC[Format value or calculate YoY change]
    CALC --> ANSWER[Answer with SEC source]
    ANSWER --> CONTEXT[Remember successful company/year/measure]
    CONTEXT -. follow-up .-> PARSE
```

The full diagrams are also available in [`assets/diagrams`](assets/diagrams/).

## Example findings

For the supplied FY2023–FY2025 figures:

- **Microsoft:** revenue increased 14.9% in FY2025; net income increased 15.5%.
- **Tesla:** revenue declined 2.9% in FY2025; net income declined 46.1%, while operating cash flow remained positive at $14.7B.
- **Apple:** revenue increased 6.4% and net income increased 19.5% in FY2025; operating cash flow was $111.5B.

These are descriptive comparisons, not explanations of cause or forecasts. Fiscal year ends differ (Microsoft in June, Tesla in December, Apple in September), so “FY2025” is not a shared calendar period. See [results and limitations](docs/results.md).

## Architecture at a glance

```mermaid
flowchart TD
    Q[Question] --> N[Normalize and match known phrases]
    N --> F{Company, year, measure?}
    F -- Missing --> C[Ask a clarification or show examples]
    F -- Complete --> I{Lookup, growth, or comparison}
    I --> R[Read bundled CSV]
    R --> V{Requested rows available?}
    V -- No --> G[Explain supported fiscal years]
    V -- Yes --> S[Format answer and source link]
    S --> M[Update in-memory conversation state]
```

## Project layout

```text
tenk-insights/
├── README.md
├── app.py
├── financial_chatbot.py
├── data/
│   ├── financial_data.csv
│   └── financial_data.xlsx
├── notebooks/financial_analysis.ipynb
├── docs/                 # learning notes, methodology, design, results, sources
├── assets/diagrams/      # Mermaid source diagrams
├── tests/
├── results/              # captured test output
├── certificate/          # completion certificate
└── .github/workflows/    # automated test workflow
```

## Data and assumptions

- Monetary values are **USD millions**. The chatbot also displays the equivalent in billions.
- Revenue, net income, and operating cash flow are annual flows. Assets and liabilities are fiscal year-end balances.
- Apple's filing labels revenue as net sales; the normalized dataset uses a common `total_revenue` field.
- SEC source URLs and comparative period notes travel with every row.
- The companies have different reporting calendars and business models. Compare trends within a company with care; treat cross-company comparisons as a broad orientation.
- The data is static and intended for learning. No valuation, forecasting, or investment decision should rely on this prototype.

For detailed explanations, start with [learning notes](docs/learning-notes.md), [methodology](docs/data-methodology.md), and [chatbot design](docs/chatbot-design.md).

## One-line clone, install, test, and run

```bash
git clone https://github.com/DharmiSapariya/tenk-insights.git && cd tenk-insights && python -m pip install -r requirements.txt && python -m unittest discover -s tests -v && python app.py
```

## Push it yourself

This project is prepared locally; no changes have been pushed. After downloading the project ZIP, this single shell line clones your empty repository, unpacks the project into it, commits the files, and pushes the `main` branch. Replace the ZIP path with where your browser saved it:

```bash
git clone https://github.com/DharmiSapariya/tenk-insights.git && cd tenk-insights && unzip -o ~/Downloads/tenk-insights-project.zip -d . && git add . && git commit -m "Build BCG X financial insights chatbot" && git push -u origin main
```

Review the extracted files before running the command. The final `git push` is the only step that writes to GitHub.

## Certificate of completion

This repository was prepared as a project following the BCG X GenAI Job Simulation. The certificate records completion of **Data extraction and initial analysis** and **Developing an AI-powered financial chatbot**.

[Open the BCG X GenAI Job Simulation certificate](certificate/BCG-X-GenAI-Job-Simulation-Certificate.pdf)
