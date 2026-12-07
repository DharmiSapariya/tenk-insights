"""Loading and calculations for the Tenk Insights dataset.

The chatbot and the dashboard both import from here, so a number is calculated
in exactly one place. Standard library only.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

DATA_PATH = Path(__file__).parent / "data" / "financial_data.csv"

# Order matters: the first company listed here is the first one shown in answers.
IDENTITY_COLUMNS = ("company", "ticker", "fiscal_year", "fiscal_year_end", "sec_10k_url", "source_note")


def _ratio(top: str, bottom: str, scale: float) -> Callable[[dict], Optional[float]]:
    def compute(row: dict) -> Optional[float]:
        a, b = row.get(top), row.get(bottom)
        if a is None or b is None or b == 0:
            return None
        return a / b * scale
    return compute


@dataclass(frozen=True)
class Measure:
    key: str                      # short name used in code and in the dashboard
    label: str                    # how the answer words it
    aliases: tuple[str, ...]      # phrases the chatbot recognises
    definition: str               # plain-language explanation for "what is ..."
    unit: str = "usd_m"           # "usd_m" (USD millions), "pct" or "x"
    column: Optional[str] = None  # CSV column for measures read straight from the data
    compute: Optional[Callable[[dict], Optional[float]]] = None  # for ratios
    formula: str = ""

    @property
    def is_ratio(self) -> bool:
        return self.unit != "usd_m"


MEASURES: dict[str, Measure] = {
    "revenue": Measure(
        "revenue", "Total revenue", ("total revenue", "revenue", "sales", "net sales"),
        "Total revenue is the money a company earned from selling its products and services during the "
        "fiscal year, before any costs are taken off. Apple's filing calls it net sales.",
        column="total_revenue_usd_millions"),
    "net income": Measure(
        "net income", "Net income", ("net income", "net profit", "net earnings", "profit", "earnings"),
        "Net income is what is left of revenue after all expenses, interest and taxes for the fiscal year.",
        column="net_income_usd_millions"),
    "operating cash flow": Measure(
        "operating cash flow", "Operating cash flow",
        ("operating cash flow", "cash flow from operating activities", "cash from operations",
         "cash from operating activities", "cash flow"),
        "Operating cash flow is the cash the business operations generated during the fiscal year, taken "
        "from the cash flow statement. It can differ from net income because of non-cash items and timing.",
        column="operating_cash_flow_usd_millions"),
    "total assets": Measure(
        "total assets", "Total assets", ("total assets", "assets"),
        "Total assets is everything the company owns or is owed, measured on the last day of the fiscal "
        "year. It is a balance on one date, not a flow over the year.",
        column="total_assets_usd_millions"),
    "total liabilities": Measure(
        "total liabilities", "Total liabilities", ("total liabilities", "liabilities"),
        "Total liabilities is everything the company owes, measured on the last day of the fiscal year. "
        "It is broader than borrowings.",
        column="total_liabilities_usd_millions"),
    "profit margin": Measure(
        "profit margin", "Profit margin", ("net profit margin", "profit margin", "net margin"),
        "Profit margin shows how much of each dollar of revenue ended up as net income.",
        unit="pct", compute=_ratio("net_income_usd_millions", "total_revenue_usd_millions", 100),
        formula="net income / total revenue x 100"),
    "liabilities to assets": Measure(
        "liabilities to assets", "Liabilities-to-assets ratio",
        ("liabilities to assets ratio", "liabilities to assets", "liabilities assets ratio"),
        "Liabilities-to-assets compares what the company owes with what it owns at fiscal year end. It is a "
        "simple balance-sheet comparison, not a credit assessment.",
        unit="pct", compute=_ratio("total_liabilities_usd_millions", "total_assets_usd_millions", 100),
        formula="total liabilities / total assets x 100"),
    "cash conversion": Measure(
        "cash conversion", "Cash conversion",
        ("operating cash flow to net income", "cash flow to net income", "cash conversion"),
        "Cash conversion compares operating cash flow with net income. A value near 1.0x means reported "
        "profit was backed by about the same amount of operating cash that year; below 1.0x means less.",
        unit="x", compute=_ratio("operating_cash_flow_usd_millions", "net_income_usd_millions", 1),
        formula="operating cash flow / net income"),
}

AMOUNT_MEASURES = [m for m in MEASURES.values() if not m.is_ratio]
RATIO_MEASURES = [m for m in MEASURES.values() if m.is_ratio]


# ---------------------------------------------------------------- loading

def load_records(path: str | Path = DATA_PATH) -> list[dict]:
    """Read the CSV into typed records. Raises ValueError with the row number on bad data."""
    path = Path(path)
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        fieldnames = reader.fieldnames or []
        needed = set(IDENTITY_COLUMNS) | {m.column for m in AMOUNT_MEASURES}
        missing = needed - set(fieldnames)
        if missing:
            raise ValueError("Dataset is missing required columns: " + ", ".join(sorted(missing)))
        records, seen = [], set()
        for line_no, raw in enumerate(reader, start=2):  # line 1 is the header
            row = {k: (v or "").strip() for k, v in raw.items() if k is not None}
            try:
                row["fiscal_year"] = int(row["fiscal_year"])
            except ValueError:
                raise ValueError(f"Row {line_no}: fiscal_year {row['fiscal_year']!r} is not a whole number") from None
            for measure in AMOUNT_MEASURES:
                text = row[measure.column]
                if text == "":
                    row[measure.column] = None  # a blank cell means "not reported", not zero
                    continue
                try:
                    row[measure.column] = float(text.replace(",", ""))
                except ValueError:
                    raise ValueError(f"Row {line_no}: {measure.column} {text!r} is not a number") from None
            key = (row["company"].casefold(), row["fiscal_year"])
            if key in seen:
                raise ValueError(f"Row {line_no}: duplicate record for {row['company']} FY{row['fiscal_year']}")
            seen.add(key)
            records.append(row)
    if not records:
        raise ValueError(f"No financial records found in {path}")
    return records


def company_names(records: list[dict]) -> list[str]:
    """Company names in the order they first appear in the file."""
    names: list[str] = []
    for row in records:
        if row["company"] not in names:
            names.append(row["company"])
    return names


def available_years(records: list[dict]) -> list[int]:
    return sorted({row["fiscal_year"] for row in records})


def find_row(records: list[dict], company: str, year: int) -> Optional[dict]:
    return next((r for r in records if r["company"].casefold() == company.casefold() and r["fiscal_year"] == year), None)


def company_rows(records: list[dict], company: str) -> list[dict]:
    return sorted((r for r in records if r["company"].casefold() == company.casefold()), key=lambda r: r["fiscal_year"])


# ---------------------------------------------------------------- calculations

def value_of(row: Optional[dict], measure: Measure) -> Optional[float]:
    """The figure for one measure in one record, or None if it is not available."""
    if row is None:
        return None
    if measure.compute is not None:
        return measure.compute(row)
    return row.get(measure.column)


def pct_change(old: Optional[float], new: Optional[float]) -> Optional[float]:
    """Percentage change from old to new. None when the base is missing, zero or negative,
    because a percentage from a zero or negative base is not meaningful."""
    if old is None or new is None or old <= 0:
        return None
    return (new / old - 1) * 100


def cagr(first: Optional[float], last: Optional[float], periods: int) -> Optional[float]:
    """Compound annual growth rate in percent over a number of yearly periods."""
    if first is None or last is None or first <= 0 or last <= 0 or periods < 1:
        return None
    return ((last / first) ** (1 / periods) - 1) * 100


def change_between(old: Optional[float], new: Optional[float], measure: Measure) -> tuple[Optional[float], str]:
    """Change between two values of a measure, as (number, unit).

    Amounts use percentage change. Ratios are already percentages or multiples, so the
    honest comparison is the plain difference (percentage points, or turns of 'x')."""
    if measure.unit == "usd_m":
        return pct_change(old, new), "%"
    if old is None or new is None:
        return None, "pp" if measure.unit == "pct" else "x"
    return new - old, "pp" if measure.unit == "pct" else "x"


# ---------------------------------------------------------------- formatting

def format_value(value: Optional[float], unit: str, billions: bool = True) -> str:
    """Readable text for a figure. Amounts are USD millions, optionally with a billions hint."""
    if value is None:
        return "n/a"
    if unit == "pct":
        return f"{value:.1f}%"
    if unit == "x":
        return f"{value:.2f}x"
    text = f"${value:,.0f} million"
    if billions and abs(value) >= 1000:
        text += f" (about ${value / 1000:,.1f} billion)"
    return text
