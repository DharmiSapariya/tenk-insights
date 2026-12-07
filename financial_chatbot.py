#!/usr/bin/env python3
"""Rule-based conversational interface over the bundled financial dataset."""
from __future__ import annotations
import argparse, csv, re
from pathlib import Path

DATA_PATH = Path(__file__).parent / "data" / "financial_data.csv"
COMPANIES = {"microsoft": ("microsoft", "msft"), "tesla": ("tesla", "tsla"), "apple": ("apple", "aapl")}
METRICS = {
 "revenue": ("Total revenue", "total_revenue_usd_millions", ("total revenue", "revenue", "sales")),
 "net income": ("Net income", "net_income_usd_millions", ("net income", "net profit", "profit")),
 "operating cash flow": ("Operating cash flow", "operating_cash_flow_usd_millions", ("cash flow from operating activities", "operating cash flow", "cash flow")),
 "total assets": ("Total assets", "total_assets_usd_millions", ("total assets", "assets")),
 "total liabilities": ("Total liabilities", "total_liabilities_usd_millions", ("total liabilities", "liabilities")),
}
EXAMPLES = ("Examples: 'What was Microsoft's revenue in 2025?', 'How did Tesla net income change in 2025?', "
            "'Compare Apple and Microsoft revenue in 2025'. Follow-ups such as 'And net income?' use the last company and year.")

def load_records(path: str | Path = DATA_PATH) -> list[dict[str, str]]:
    with Path(path).open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        raise ValueError(f"No financial records found in {path}")
    required = {"company", "ticker", "fiscal_year", *[spec[1] for spec in METRICS.values()]}
    missing = required - rows[0].keys()
    if missing:
        raise ValueError("Dataset is missing required columns: " + ", ".join(sorted(missing)))
    return rows

def _contains_phrase(text: str, phrase: str) -> bool:
    return re.search(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", text) is not None

def _find_companies(text: str) -> list[str]:
    return [name.title() for name, aliases in COMPANIES.items() if any(_contains_phrase(text, alias) for alias in aliases)]

def _find_metric(text: str) -> str | None:
    for key, (_, _, aliases) in METRICS.items():
        if any(_contains_phrase(text, alias) for alias in sorted(aliases, key=len, reverse=True)):
            return key
    return None

def _fmt_millions(value: float) -> str:
    return f"${value:,.0f} million (${value / 1000:,.2f} billion)"

def _source(row: dict) -> str:
    url = row.get("sec_10k_url", "").strip()
    return f" Source: {url}" if url else ""

def _records_for(records: list[dict], company: str) -> list[dict]:
    return sorted((r for r in records if r["company"].casefold() == company.casefold()), key=lambda r: int(r["fiscal_year"]))

def answer_query(query: str, records: list[dict], state: dict | None = None) -> str:
    """Return a grounded answer, clarifying prompt, or supported-query help."""
    state = state if state is not None else {}
    text = query.casefold().strip()
    if text in {"", "help", "?", "what can you do"}:
        return "I can look up revenue, net income, operating cash flow, assets, liabilities, year-over-year change, and two-company comparisons. " + EXAMPLES
    if text == "reset":
        state.clear()
        return "Conversation cleared. " + EXAMPLES
    if re.search(r"\b(forecast|predict|prediction|stock price|profit margin|gross profit|free cash flow)\b", text):
        return "That question is outside the supported measures. " + EXAMPLES
    companies = _find_companies(text)
    metric = _find_metric(text) or state.get("metric")
    year_match = re.search(r"\b(?:fy\s*)?(20\d{2})\b", text)
    year = int(year_match.group(1)) if year_match else None
    is_growth = any(token in text for token in ("growth", "change", "changed", "grew", "increased", "decreased", "declined", "year over year", "year-over-year", "yoy", "last year"))
    is_comparison = any(token in text for token in ("compare", " versus ", " vs ", "between ")) and len(companies) > 1
    if not (companies or year_match or _find_metric(text) or is_growth):
        return "I couldn't match that question. " + EXAMPLES
    if len(companies) > 1 and is_growth:
        return "For growth, ask about one company at a time. " + EXAMPLES
    if not companies and state.get("company"):
        companies = [state["company"]]
    latest_year = max(int(r["fiscal_year"]) for r in records)
    year = year if year is not None else state.get("year", latest_year)
    if not metric:
        return "Which measure do you mean: revenue, net income, operating cash flow, assets, or liabilities? " + EXAMPLES
    if is_comparison:
        selected = [next((r for r in records if r["company"].casefold() == co.casefold() and int(r["fiscal_year"]) == year), None) for co in companies]
        if any(row is None for row in selected):
            return f"I couldn't find all requested data for FY{year}. Available years: {', '.join(map(str, sorted({int(r['fiscal_year']) for r in records})))}."
        label, column, _ = METRICS[metric]
        result = f"FY{year} {label}: " + "; ".join(f"{row['company']}: {_fmt_millions(float(row[column]))}" for row in selected) + "."
        state.update(company=companies[-1], year=year, metric=metric)
        return result + " Sources: " + " | ".join(row["sec_10k_url"] for row in selected)
    if not companies:
        return "Which company should I look up: Microsoft, Tesla, or Apple? " + EXAMPLES
    company = companies[-1]
    rows = _records_for(records, company)
    current = next((r for r in rows if int(r["fiscal_year"]) == year), None)
    if current is None:
        available = ", ".join(r["fiscal_year"] for r in rows)
        return f"I couldn't find {company} data for FY{year}. Available fiscal years: {available}."
    label, column, _ = METRICS[metric]
    if is_growth:
        previous = next((r for r in rows if int(r["fiscal_year"]) == year - 1), None)
        if previous is None:
            return f"I need FY{year-1} data to calculate {company}'s {label.lower()} change for FY{year}."
        old, new = float(previous[column]), float(current[column])
        if old == 0:
            return f"I can't calculate a percentage change because {company}'s FY{year-1} {label.lower()} is zero."
        change = (new / old - 1) * 100
        verb = "increased" if change >= 0 else "decreased"
        result = f"{company}'s {label.lower()} {verb} by {abs(change):.1f}% from FY{year-1} ({_fmt_millions(old)}) to FY{year} ({_fmt_millions(new)})."
    else:
        result = f"{company}'s {label.lower()} for FY{year} (fiscal year ended {current['fiscal_year_end']}) was {_fmt_millions(float(current[column]))}."
    state.update(company=company, year=year, metric=metric)
    return result + _source(current)

def run_cli(data_path: str | Path = DATA_PATH) -> None:
    records = load_records(data_path)
    state: dict = {}
    print("Tenk Insights | financial chatbot prototype")
    print("Ask a question, type 'help' for examples, or 'quit' to exit.")
    while True:
        try:
            query = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nBot: Goodbye.")
            break
        if query.strip().casefold() in {"quit", "exit"}:
            print("Bot: Goodbye.")
            break
        print("Bot:", answer_query(query, records, state))

def main() -> None:
    parser = argparse.ArgumentParser(description="Ask rule-based questions about the bundled financial dataset.")
    parser.add_argument("--data", type=Path, default=DATA_PATH, help="CSV path (defaults to data/financial_data.csv)")
    parser.add_argument("--ask", metavar="QUESTION", help="Print one answer and exit")
    args = parser.parse_args()
    if args.ask is not None:
        print(answer_query(args.ask, load_records(args.data)))
        return
    run_cli(args.data)

if __name__ == "__main__":
    main()
