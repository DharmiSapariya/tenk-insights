# Next steps beyond the prototype

1. **Data validation:** Build a repeatable SEC filing ingestion process, reconcile totals to XBRL facts, and retain accession numbers and filing dates.
2. **Intent parsing:** Add a separate parser that returns structured intent, company, fiscal year, and metric; keep retrieval logic deterministic.
3. **Period ambiguity:** Ask whether the user means fiscal or calendar year and make cross-company period alignment explicit.
4. **Evaluation:** Expand the test set with paraphrases, typos, missing entities, conflicting context, zero baselines, and unsupported metrics.
5. **Interface:** Add a small web UI with visible sources and a selected-company trend chart.
6. **Governance:** Version datasets, log answer provenance, review stale data, and avoid personalized investment recommendations.
