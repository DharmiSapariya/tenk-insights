# Next steps

Done since the first version: a Streamlit dashboard, charts, comparison and ranking answers, three ratios,
growth across any two years, and tests for the failure cases.

Still open:

1. **Data validation.** Pull the figures from SEC XBRL data instead of entering them by hand, reconcile them with the
   CSV, and keep the accession number and filing date for each row.
2. **Net income basis.** Record whether each net income figure includes non-controlling interests, and use the same
   basis for every company.
3. **More coverage.** More companies and years, with a column for restatements.
4. **Intent parsing.** If an LLM is ever added, use it only to turn a question into company, measure and year.
   Retrieval and calculation should stay in `finance.py`, and every number should still come from the CSV.
5. **Period alignment.** Offer a calendar-year view for companies whose fiscal years end on different dates.
6. **Deployment.** A hosted dashboard, once the data is trustworthy enough to publish.
