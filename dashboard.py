"""Streamlit dashboard for Tenk Insights.  Run with:  streamlit run dashboard.py

Every number on this page comes from finance.py, the same module the chatbot uses.
"""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from finance import (AMOUNT_MEASURES, MEASURES, available_years, change_between, company_names, find_row,
                     format_value, load_records, value_of)
from financial_chatbot import answer_query

st.set_page_config(page_title="Tenk Insights", layout="wide")

# One colour per company, kept the same on every chart. Unknown companies fall back to the spare list.
COMPANY_COLOURS = {"Microsoft": "#2F6DB5", "Tesla": "#C0453A", "Apple": "#6B7280"}
SPARE_COLOURS = ["#2A9D8F", "#B08900", "#7B5EA7", "#3D405B"]
SERIES_COLOURS = ["#1F3A5F", "#2A9D8F"]   # two-series charts (net income vs operating cash flow)
SUGGESTIONS = [
    "Did Apple's cash from operations rise with earnings in FY2025?",
    "Which company had the highest profit margin?",
    "Compare Microsoft and Tesla revenue growth in 2025",
    "What is cash conversion?",
]


@st.cache_data(show_spinner=False)
def get_records() -> list[dict]:
    return load_records()


def colour_scale(companies: list[str]) -> alt.Scale:
    spare = iter(SPARE_COLOURS)
    colours = [COMPANY_COLOURS.get(name) or next(spare, "#888888") for name in companies]
    return alt.Scale(domain=companies, range=colours)


def axis_title(measure) -> str:
    return {"usd_m": "USD billions", "pct": "Percent", "x": "Times (x)"}[measure.unit]


def short(value: float | None, unit: str) -> str:
    """Compact text for metric cards."""
    if value is None:
        return "n/a"
    return f"${value / 1000:,.1f}B" if unit == "usd_m" else format_value(value, unit)


def values_frame(records, measure, companies) -> pd.DataFrame:
    rows = []
    for row in records:
        value = value_of(row, measure)
        if row["company"] in companies and value is not None:
            rows.append({"company": row["company"], "year": row["fiscal_year"], "value": value,
                         "shown": value / 1000 if measure.unit == "usd_m" else value,
                         "text": format_value(value, measure.unit, billions=False)})
    return pd.DataFrame(rows)


def changes_frame(records, measure, companies, years) -> pd.DataFrame:
    rows = []
    for company in companies:
        for earlier, later in zip(years, years[1:]):
            old, new = (value_of(find_row(records, company, y), measure) for y in (earlier, later))
            change, unit = change_between(old, new, measure)
            if change is not None:
                rows.append({"company": company, "year": later, "change": change,
                             "text": {"%": f"{change:+.1f}%", "pp": f"{change:+.1f} pp", "x": f"{change:+.2f}x"}[unit]})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- charts

def trend_chart(frame, measure, scale) -> alt.Chart:
    base = alt.Chart(frame).encode(
        x=alt.X("year:O", title=None, axis=alt.Axis(labelAngle=0, labelExpr="'FY' + datum.label")),
        y=alt.Y("shown:Q", title=axis_title(measure), scale=alt.Scale(zero=True)),
        color=alt.Color("company:N", scale=scale, legend=alt.Legend(orient="top", title=None)),
        tooltip=[alt.Tooltip("company:N"), alt.Tooltip("year:O", title="Fiscal year"),
                 alt.Tooltip("text:N", title=measure.label)])
    return (base.mark_line(strokeWidth=2.5) + base.mark_point(size=80, filled=True)).properties(height=320)


def bar_chart(frame, measure, scale) -> alt.LayerChart:
    base = alt.Chart(frame).encode(
        x=alt.X("company:N", sort="-y", title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("shown:Q", title=axis_title(measure)),
        tooltip=[alt.Tooltip("company:N"), alt.Tooltip("text:N", title=measure.label)])
    bars = base.mark_bar(size=70).encode(color=alt.Color("company:N", scale=scale, legend=None))
    labels = base.mark_text(dy=-8, fontSize=13).encode(text="text:N")
    return (bars + labels).properties(height=320)


def change_chart(frame, measure, scale) -> alt.LayerChart:
    unit_name = "percentage points" if measure.unit == "pct" else "x" if measure.unit == "x" else "% change"
    bars = alt.Chart(frame).mark_bar().encode(
        x=alt.X("year:O", title=None, axis=alt.Axis(labelAngle=0, labelExpr="'FY' + datum.label")),
        xOffset="company:N",
        y=alt.Y("change:Q", title=unit_name),
        color=alt.Color("company:N", scale=scale, legend=alt.Legend(orient="top", title=None)),
        tooltip=[alt.Tooltip("company:N"), alt.Tooltip("year:O", title="Fiscal year"),
                 alt.Tooltip("text:N", title="Change")])
    zero = alt.Chart(pd.DataFrame({"zero": [0]})).mark_rule(color="#1B2430", strokeWidth=1).encode(y="zero:Q")
    return (bars + zero).properties(height=280)


def earnings_cash_chart(records, companies, year) -> alt.Chart:
    rows = []
    for company in companies:
        row = find_row(records, company, year)
        for key in ("net income", "operating cash flow"):
            value = value_of(row, MEASURES[key])
            if value is not None:
                rows.append({"company": company, "series": MEASURES[key].label, "shown": value / 1000,
                             "text": format_value(value, "usd_m", billions=False)})
    return alt.Chart(pd.DataFrame(rows)).mark_bar().encode(
        x=alt.X("company:N", title=None, axis=alt.Axis(labelAngle=0)),
        xOffset="series:N",
        y=alt.Y("shown:Q", title="USD billions"),
        color=alt.Color("series:N", scale=alt.Scale(range=SERIES_COLOURS), legend=alt.Legend(orient="top", title=None)),
        tooltip=[alt.Tooltip("company:N"), alt.Tooltip("series:N", title="Measure"), alt.Tooltip("text:N", title="Value")],
    ).properties(height=300)


# ---------------------------------------------------------------- chat

def ask(question: str) -> None:
    records = get_records()
    reply = answer_query(question, records, st.session_state.chat_state)
    st.session_state.chat.append(("user", question))
    st.session_state.chat.append(("assistant", reply))


def as_markdown(text: str) -> str:
    # '$' would start a maths block in Markdown, and single newlines would be joined into one line.
    return text.replace("$", "\\$").replace("\n", "  \n")


# ---------------------------------------------------------------- page

try:
    records = get_records()
except (OSError, ValueError) as problem:
    st.error(f"Could not load the dataset: {problem}")
    st.stop()

names = company_names(records)
years = available_years(records)
scale_all = colour_scale(names)

st.title("Tenk Insights")
st.caption(f"Figures from the annual reports (10-K) of {', '.join(names[:-1])} and {names[-1]}, "
           f"FY{years[0]} to FY{years[-1]}. Amounts are in USD; every figure links back to its SEC filing.")

with st.sidebar:
    st.header("Filters")
    chosen = st.multiselect("Companies", names, default=names)
    measure_key = st.selectbox("Measure", list(MEASURES), format_func=lambda key: MEASURES[key].label)
    year = st.selectbox("Fiscal year", years, index=len(years) - 1, format_func=lambda y: f"FY{y}")
    st.caption("Fiscal years end on different dates: Microsoft in June, Apple in September, Tesla in December. "
               "'FY2025' is each company's own fiscal year, not the same calendar months.")

measure = MEASURES[measure_key]
if not chosen:
    st.info("Pick at least one company in the sidebar.")
    st.stop()
chosen = [name for name in names if name in chosen]   # keep the dataset's order

tab_overview, tab_trends, tab_compare, tab_ask, tab_sources = st.tabs(
    ["Overview", "Trends", "Compare", "Ask", "Sources"])

with tab_overview:
    st.subheader(f"FY{year} at a glance")
    columns = st.columns(len(chosen))
    for column, company in zip(columns, chosen):
        row, previous = find_row(records, company, year), find_row(records, company, year - 1)
        with column.container(border=True):
            st.markdown(f"**{company}**")
            if row is None:
                st.write("No data for this year.")
                continue
            st.caption(f"Fiscal year ended {row['fiscal_year_end']}")
            for key in ("revenue", "net income", "operating cash flow"):
                m = MEASURES[key]
                now, before = value_of(row, m), value_of(previous, m)
                change, _ = change_between(before, now, m)
                st.metric(m.label, short(now, m.unit), None if change is None else f"{change:+.1f}% vs FY{year - 1}")
            st.caption(f"Profit margin {short(value_of(row, MEASURES['profit margin']), 'pct')}  |  "
                       f"Liabilities to assets {short(value_of(row, MEASURES['liabilities to assets']), 'pct')}")
    st.subheader("All measures")
    table = {company: [format_value(value_of(find_row(records, company, year), m), m.unit, billions=False)
                       for m in MEASURES.values()] for company in chosen}
    st.dataframe(pd.DataFrame(table, index=[m.label for m in MEASURES.values()]))

with tab_trends:
    st.subheader(f"{measure.label} over time")
    scale = colour_scale(chosen)
    frame = values_frame(records, measure, chosen)
    if frame.empty:
        st.info("No figures for this selection.")
    else:
        st.altair_chart(trend_chart(frame, measure, scale))
        change_frame = changes_frame(records, measure, chosen, years)
        label = "Change from the previous fiscal year" + (" (percentage points)" if measure.unit == "pct" else "")
        st.subheader(label)
        if change_frame.empty:
            st.info("A change needs two fiscal years of data.")
        else:
            st.altair_chart(change_chart(change_frame, measure, scale))
    if measure.formula:
        st.caption(f"{measure.label} = {measure.formula}.")

with tab_compare:
    st.subheader(f"{measure.label}, FY{year}")
    frame = values_frame(records, measure, chosen)
    frame = frame[frame["year"] == year] if not frame.empty else frame
    if frame.empty:
        st.info("No figures for this selection.")
    else:
        st.altair_chart(bar_chart(frame, measure, colour_scale(chosen)))
    st.subheader(f"Net income and operating cash flow, FY{year}")
    st.altair_chart(earnings_cash_chart(records, chosen, year))
    st.caption("Cash conversion (operating cash flow divided by net income): " + ", ".join(
        f"{company} {format_value(value_of(find_row(records, company, year), MEASURES['cash conversion']), 'x')}"
        for company in chosen) + ". " + MEASURES["cash conversion"].definition)

with tab_ask:
    st.subheader("Ask a question")
    st.caption("A rule-based chatbot reads the same dataset. It answers from the figures, cites the filing and "
               "says so when it cannot answer.")
    st.session_state.setdefault("chat", [])
    st.session_state.setdefault("chat_state", {})
    columns = st.columns(2)
    for index, question in enumerate(SUGGESTIONS):
        columns[index % 2].button(question, key=f"suggest_{index}", on_click=ask, args=(question,))
    for role, text in st.session_state.chat:
        with st.chat_message(role):
            st.markdown(as_markdown(text))
    if prompt := st.chat_input("For example: How did Tesla net income change in 2025?"):
        ask(prompt)
        st.rerun()

with tab_sources:
    st.subheader("Where each figure comes from")
    sources = pd.DataFrame([{"Company": r["company"], "Fiscal year": r["fiscal_year"],
                             "Year ended": r["fiscal_year_end"], "Filing": r["sec_10k_url"],
                             "Note": r["source_note"]} for r in records if r["company"] in chosen])
    st.dataframe(sources, hide_index=True, column_config={
        "Filing": st.column_config.LinkColumn("Filing", display_text="Open on SEC.gov")})
    export = pd.DataFrame([{"company": r["company"], "fiscal_year": r["fiscal_year"],
                            **{m.key: value_of(r, m) for m in AMOUNT_MEASURES}} for r in records
                           if r["company"] in chosen])
    st.download_button("Download these figures as CSV", export.to_csv(index=False), "tenk_insights_figures.csv", "text/csv")
    st.subheader("What the measures mean")
    for m in MEASURES.values():
        with st.expander(m.label):
            st.write(m.definition + (f" Formula: {m.formula}." if m.formula else ""))
    st.caption("A small static dataset for learning and demonstration, not investment advice.")
