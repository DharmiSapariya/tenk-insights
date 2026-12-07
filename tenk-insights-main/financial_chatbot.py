#!/usr/bin/env python3
"""Rule-based question answering over the bundled 10-K dataset.

No language model is involved. A question is turned into companies, measures and
fiscal years by matching known phrases; the answer is then read from the CSV and
calculated in finance.py. If the question cannot be answered from the data, the
bot says so instead of guessing.
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from finance import (DATA_PATH, MEASURES, Measure, available_years, cagr, change_between, company_names,
                     company_rows, find_row, format_value, load_records, value_of)

__all__ = ["answer_query", "load_records", "main"]

EXAMPLES = ("Examples: 'What was Microsoft's revenue in 2025?', 'How did Tesla net income change in 2025?', "
            "'Compare Apple and Microsoft revenue in 2025'.")
HELP_TIPS = (" More: 'Which company had the highest profit margin?', 'Apple revenue trend', 'What is operating "
             "cash flow?'. Follow-ups such as 'And net income?' or 'And growth?' reuse the last company, year and "
             "measure. 'Latest' or 'last year' means the most recent fiscal year in the data.")

# Phrases that need a specific answer because the dataset cannot support them.
UNSUPPORTED = [
    (r"\b(forecast\w*|predict\w*|projection\w*|outlook|next year)\b",
     "I only report what the filings show, so I can't forecast."),
    (r"\b(stock price|share price|market cap\w*|valuation|should i (?:buy|sell|invest))\b",
     "The dataset has no market prices, so I can't answer questions about stock price or valuation."),
    (r"\b(gross profit|gross margin|operating profit|operating income|operating margin|ebitda|free cash flow|"
     r"eps|earnings per share|dividends?)\b",
     "That measure is not in the dataset."),
    (r"\b(debt|borrowings?|loans?)\b",
     "The dataset has total liabilities, which is broader than debt, but no separate debt figure."),
]

GROWTH = re.compile(r"\b(growth|grow\w*|grew|change[ds]?|increas\w*|decreas\w*|declin\w*|rise|rose|risen|fall|fell|"
                    r"drop\w*|yoy|year over year)\b")
CAGR = re.compile(r"\b(cagr|compound\w*|annuali[sz]ed|annual growth rate)\b")
TREND = re.compile(r"\b(trend|history|over time|each year|every year|all years|by year|year by year)\b")
COMPARE = re.compile(r"\b(compare|comparison|versus|vs|against)\b")
RANK_MAX = re.compile(r"\b(highest|largest|biggest|greatest|best|top|fastest|most(?! recent))\b")
RANK_MIN = re.compile(r"\b(lowest|smallest|least|worst|slowest)\b")
LATEST = re.compile(r"\b(latest|most recent|last year|this year|current|newest|last fiscal year)\b")
WHY = re.compile(r"\b(why|reasons?|cause[ds]?|behind)\b")
EXPLAIN = re.compile(r"\b(what is|what are|what's|whats|define|definition of|explain|meaning of|"
                     r"what does .* mean|how is .* calculated|how do you calculate|formula)\b")


class _CannotAnswer(Exception):
    """Raised with the message to show when the data cannot answer the question."""


@dataclass
class Query:
    companies: list[str]
    measures: list[Measure]
    years: list[int]
    growth: bool = False
    cagr: bool = False
    trend: bool = False
    compare: bool = False
    rank: Optional[str] = None      # "max" or "min"
    latest: bool = False


@dataclass
class Result:
    lines: list[str] = field(default_factory=list)
    rows: list[dict] = field(default_factory=list)   # records used, for source links and fiscal-year notes


# ---------------------------------------------------------------- parsing

def _normalise(query: str) -> str:
    text = query.casefold().strip().replace("\u2019", "'").replace("\u2018", "'")
    text = re.sub(r"[-\u2013\u2014]", " ", text)
    return re.sub(r"\s+", " ", text)


def _find_terms(text: str, vocabulary: dict[str, tuple[str, ...]]) -> list[str]:
    """Keys whose phrases appear in the text, in the order they appear.

    The longest phrase wins when two overlap, so 'net income' is not also read as
    'income' and 'profit margin' is not also read as 'profit'."""
    pairs = sorted(((alias, key) for key, aliases in vocabulary.items() for alias in aliases),
                   key=lambda pair: -len(pair[0]))
    taken: list[tuple[int, int]] = []
    hits: list[tuple[int, str]] = []
    for alias, key in pairs:
        for match in re.finditer(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", text):
            if any(match.start() < end and start < match.end() for start, end in taken):
                continue
            taken.append((match.start(), match.end()))
            hits.append((match.start(), key))
    ordered: list[str] = []
    for _, key in sorted(hits):
        if key not in ordered:
            ordered.append(key)
    return ordered


def _find_years(text: str) -> list[int]:
    years: list[int] = []
    for match in re.finditer(r"\b(?:fy\s*)?(20\d{2})\b|\bfy\s*'?(\d{2})\b", text):
        year = int(match.group(1)) if match.group(1) else 2000 + int(match.group(2))
        if year not in years:
            years.append(year)
    return years


def _parse(text: str, records: list[dict]) -> Query:
    tickers = {}
    for row in records:
        tickers.setdefault(row["company"], row["ticker"].casefold())
    company_vocab = {name: (name.casefold(), tickers[name]) for name in company_names(records)}
    measure_vocab = {key: measure.aliases for key, measure in MEASURES.items()}
    return Query(
        companies=_find_terms(text, company_vocab),
        measures=[MEASURES[key] for key in _find_terms(text, measure_vocab)],
        years=_find_years(text),
        growth=bool(GROWTH.search(text)),
        cagr=bool(CAGR.search(text)),
        trend=bool(TREND.search(text)),
        compare=bool(COMPARE.search(text)),
        rank="max" if RANK_MAX.search(text) else "min" if RANK_MIN.search(text) else None,
        latest=bool(LATEST.search(text)),
    )


# ---------------------------------------------------------------- small helpers

def _join(names: list[str], word: str = "or") -> str:
    return ", ".join(names[:-1]) + f", {word} " + names[-1] if len(names) > 1 else names[0]


def _row(records: list[dict], company: str, year: int) -> dict:
    row = find_row(records, company, year)
    if row is None:
        years = ", ".join(str(r["fiscal_year"]) for r in company_rows(records, company))
        raise _CannotAnswer(f"I couldn't find {company} data for FY{year}. Available fiscal years: {years}.")
    return row


def _figure(row: dict, measure: Measure) -> float:
    value = value_of(row, measure)
    if value is None:
        raise _CannotAnswer(f"The dataset has no {measure.label.lower()} figure for {row['company']} FY{row['fiscal_year']}.")
    return value


def _change_text(change: Optional[float], unit: str) -> str:
    if change is None:
        return "n/a"
    return {"%": f"{change:+.1f}%", "pp": f"{change:+.1f} pp", "x": f"{change:+.2f}x"}[unit]


def _growth_figures(records: list[dict], company: str, measure: Measure, start: int, end: int):
    """Both records and the change between them for one company."""
    new_row = _row(records, company, end)
    old_row = find_row(records, company, start)
    if old_row is None:
        first = company_rows(records, company)[0]["fiscal_year"]
        raise _CannotAnswer(f"I need FY{start} data to calculate {company}'s {measure.label.lower()} change "
                            f"for FY{end}. The earliest year I have for {company} is FY{first}.")
    old, new = _figure(old_row, measure), _figure(new_row, measure)
    change, unit = change_between(old, new, measure)
    return old_row, new_row, old, new, change, unit


def _fiscal_note(rows: list[dict]) -> str:
    """Mention differing year-end dates when companies are shown side by side."""
    ends = {r["company"]: r["fiscal_year_end"] for r in rows}
    if len(ends) > 1 and len({end[5:] for end in ends.values()}) > 1:
        return "Note: fiscal years end on different dates (" + ", ".join(f"{c} {e}" for c, e in ends.items()) + ")."
    return ""


# ---------------------------------------------------------------- answer builders

def _lookup(records, measure, company, year) -> Result:
    row = _row(records, company, year)
    value = _figure(row, measure)
    text = (f"{company}'s {measure.label.lower()} for FY{year} (fiscal year ended {row['fiscal_year_end']}) "
            f"was {format_value(value, measure.unit)}.")
    if measure.formula:
        text += f" Calculated as {measure.formula}."
    return Result([text], [row])


def _growth(records, measure, company, start, end) -> Result:
    old_row, new_row, old, new, change, unit = _growth_figures(records, company, measure, start, end)
    label = measure.label.lower()
    old_t, new_t = format_value(old, measure.unit, billions=False), format_value(new, measure.unit, billions=False)
    if change is None:
        raise _CannotAnswer(f"I can't calculate a percentage change for {company}'s {label} because the FY{start} "
                            f"figure ({old_t}) is zero or negative. FY{end} was {new_t}.")
    size = abs(change)
    amount = f"{size:.1f}%" if unit == "%" else f"{size:.1f} percentage points" if unit == "pp" else f"{size:.2f}x"
    if round(size, 2 if unit == "x" else 1) == 0:
        text = f"{company}'s {label} was essentially unchanged: {old_t} in FY{start} and {new_t} in FY{end}."
    else:
        verb = "increased" if change > 0 else "decreased"
        text = f"{company}'s {label} {verb} by {amount}, from {old_t} in FY{start} to {new_t} in FY{end}."
    return Result([text], [old_row, new_row])


def _history(records, measure, company) -> Result:
    rows = company_rows(records, company)
    parts = [f"FY{r['fiscal_year']} {format_value(value_of(r, measure), measure.unit, billions=False)}" for r in rows]
    return Result([f"{company}'s {measure.label.lower()} by fiscal year: " + "; ".join(parts) + "."], rows)


def _compound(records, measure, company, years) -> Result:
    if measure.is_ratio:
        raise _CannotAnswer(f"A compound growth rate doesn't apply to {measure.label.lower()}, which is already a ratio.")
    rows = company_rows(records, company)
    start, end = (min(years), max(years)) if len(years) > 1 else (rows[0]["fiscal_year"], rows[-1]["fiscal_year"])
    first, last = _row(records, company, start), _row(records, company, end)
    rate = cagr(_figure(first, measure), _figure(last, measure), end - start) if end > start else None
    if rate is None:
        raise _CannotAnswer(f"I can't calculate a compound growth rate for {company}'s {measure.label.lower()} "
                            f"between FY{start} and FY{end}.")
    verb = "grew" if rate >= 0 else "shrank"
    return Result([f"{company}'s {measure.label.lower()} {verb} at a compound annual rate of {abs(rate):.1f}% "
                   f"between FY{start} and FY{end} ({end - start} yearly periods)."], [first, last])


def _side_by_side(records, measure, companies, year, growth_span, rank) -> Result:
    """One measure for several companies: values, or changes when growth_span is (start, end)."""
    scored: list[tuple[str, Optional[float], str]] = []   # (company, number used for ordering, text shown)
    rows: list[dict] = []
    for company in companies:
        if growth_span:
            old_row, new_row, _, _, change, unit = _growth_figures(records, company, measure, *growth_span)
            scored.append((company, change, _change_text(change, unit) if change is not None
                           else "n/a (zero or negative base)"))
            rows += [old_row, new_row]
        else:
            row = _row(records, company, year)
            value = _figure(row, measure)
            scored.append((company, value, format_value(value, measure.unit)))
            rows.append(row)
    if rank:
        scored.sort(key=lambda item: (item[1] is None, -(item[1] or 0) if rank == "max" else (item[1] or 0)))
    usable = sorted((s for s in scored if s[1] is not None), key=lambda s: -s[1])
    if growth_span:
        head = f"{measure.label} change, FY{growth_span[0]} to FY{growth_span[1]}"
    else:
        head = f"FY{year} {measure.label}"
    if rank:
        head += ", highest first" if rank == "max" else ", lowest first"
    line = head + ": " + "; ".join(f"{name}: {text}" for name, _, text in scored) + "."
    if len(usable) > 1 and usable[0][1] != usable[1][1] and not rank:
        line += f" {'Higher' if len(usable) == 2 else 'Highest'}: {usable[0][0]}."
    return Result([line], rows)


# ---------------------------------------------------------------- dispatcher

def _definitions(measures: list[Measure]) -> str:
    parts = []
    for measure in measures:
        text = measure.definition
        if measure.formula:
            text += f" Formula: {measure.formula}."
        parts.append(text)
    return "\n".join(parts)


def _why_reply(companies: list[str], year: Optional[int], records: list[dict]) -> str:
    text = ("I can report what changed in the figures but not why. The reasons are in the management discussion "
            "section of each 10-K.")
    urls = []
    for company in companies:
        rows = [r for r in company_rows(records, company) if year is None or r["fiscal_year"] == year]
        for row in rows[-1:]:
            if row["sec_10k_url"] and row["sec_10k_url"] not in urls:
                urls.append(row["sec_10k_url"])
    return text + (" Filing: " + " | ".join(urls) if urls else "")


def answer_query(query: str, records: list[dict], state: Optional[dict] = None) -> str:
    """Return an answer, a clarifying question, or help for unsupported requests.

    `state` remembers the last companies, year and measures so that short
    follow-ups like "And net income?" work. Only successful answers update it."""
    state = state if state is not None else {}
    text = _normalise(query)
    names = company_names(records)
    years_in_data = available_years(records)
    scope = (f"The dataset covers {_join(names, 'and')} for FY{years_in_data[0]} to FY{years_in_data[-1]}: revenue, net "
             "income, operating cash flow, total assets, total liabilities and three ratios.")

    if text in {"", "help", "?", "what can you do", "hi", "hello", "hey"}:
        return scope + " I can look things up, calculate changes, compare companies and rank them. " + EXAMPLES + HELP_TIPS
    if text == "reset":
        state.clear()
        return "Conversation cleared. " + EXAMPLES
    for pattern, note in UNSUPPORTED:
        if re.search(pattern, text):
            return f"{note} {scope}"

    q = _parse(text, records)
    if WHY.search(text):
        year = q.years[0] if q.years else state.get("year")
        return _why_reply(q.companies or state.get("companies", []), year, records)
    if EXPLAIN.search(text) and q.measures and not q.companies and not q.years:
        return _definitions(q.measures)
    if not (q.companies or q.measures or q.years or q.growth or q.cagr or q.trend or q.rank or q.latest):
        return "I couldn't match that question. " + EXAMPLES

    measures = q.measures or [MEASURES[key] for key in state.get("measures", [])]
    if not measures:
        return ("Which measure do you mean: revenue, net income, operating cash flow, assets, liabilities, "
                "profit margin, liabilities-to-assets or cash conversion? " + EXAMPLES)

    # Comparing or ranking without naming two companies means "all of them".
    all_companies = bool(q.rank) and len(q.companies) < 2
    all_companies = all_companies or (q.compare and not q.companies and len(q.measures) == 1)
    companies = names if all_companies else (q.companies or state.get("companies", []))
    if not companies:
        return f"Which company should I look up: {_join(names)}? " + EXAMPLES

    latest = years_in_data[-1]
    years = q.years or ([latest] if q.latest else [state.get("year", latest)])
    year = max(years)
    span = (min(years), max(years)) if len(years) > 1 else (year - 1, year)

    result = Result()
    try:
        for measure in measures:
            if len(companies) > 1 and not q.trend and not q.cagr:
                part = _side_by_side(records, measure, companies, year, span if q.growth else None, q.rank)
                result.lines += part.lines
                result.rows += part.rows
                continue
            for company in companies:
                if q.trend:
                    part = _history(records, measure, company)
                elif q.cagr:
                    part = _compound(records, measure, company, q.years)
                elif q.growth:
                    part = _growth(records, measure, company, *span)
                elif len(years) > 1:
                    pieces = [_lookup(records, measure, company, y) for y in sorted(years)]
                    part = Result([" ".join(p.lines[0] for p in pieces)], [p.rows[0] for p in pieces])
                else:
                    part = _lookup(records, measure, company, year)
                result.lines += part.lines
                result.rows += part.rows
    except _CannotAnswer as problem:
        return str(problem)

    state["measures"] = [m.key for m in measures]
    state["year"] = year
    if not all_companies:
        state["companies"] = companies

    final_rows = [r for r in result.rows if r["fiscal_year"] == max(x["fiscal_year"] for x in result.rows)]
    note = _fiscal_note(final_rows) if len(companies) > 1 else ""
    urls = list(dict.fromkeys(r["sec_10k_url"] for r in result.rows if r["sec_10k_url"]))
    sources = (f"Source: {urls[0]}" if len(urls) == 1 else "Sources: " + " | ".join(urls)) if urls else ""
    lines = result.lines + ([note] if note else [])
    if len(lines) == 1:
        return " ".join(part for part in (lines[0], sources) if part)
    return "\n".join(lines + ([sources] if sources else []))


# ---------------------------------------------------------------- command line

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
        if not sys.stdin.isatty():
            print(query)   # piped input is not echoed by the terminal, so transcripts need it printed
        if query.strip().casefold() in {"quit", "exit"}:
            print("Bot: Goodbye.")
            break
        print("Bot:", answer_query(query, records, state))


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask rule-based questions about the bundled financial dataset.")
    parser.add_argument("--data", type=Path, default=DATA_PATH, help="CSV path (defaults to data/financial_data.csv)")
    parser.add_argument("--ask", metavar="QUESTION", help="Print one answer and exit")
    args = parser.parse_args()
    try:
        records = load_records(args.data)
    except (OSError, ValueError) as problem:
        raise SystemExit(f"Could not load the dataset: {problem}")
    if args.ask is not None:
        print(answer_query(args.ask, records))
        return
    run_cli(args.data)


if __name__ == "__main__":
    main()
