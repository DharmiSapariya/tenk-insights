# Chatbot design notes

## Supported intents

| Intent | Example | Response behavior |
|---|---|---|
| Metric lookup | “What was Apple's net income in 2025?” | Retrieves company, year, and metric; returns value and fiscal year-end date |
| YoY change | “How did Tesla revenue change in 2025?” | Calculates the change from FY2024 to FY2025 |
| Company comparison | “Compare Microsoft and Apple revenue in 2025” | Returns the same metric for both requested companies and links to source filings |
| Contextual follow-up | “And net income?” | Reuses the last successful company/year, then answers the new metric |
| Help / clarification | “help” or “Tell me about Microsoft” | Lists supported topics or asks for the missing entity |

## Answer contract

1. Recognize a supported company, year, metric, and intent.
2. Retrieve the requested row(s) from the local CSV.
3. Calculate a percentage only when the prior year's value exists and is non-zero.
4. Format amounts in USD millions and billions.
5. Include the filing URL with a metric answer.
6. Ask a clarification question when important parameters are missing.

## State model

State is a small in-memory dictionary with `company`, `year`, and `metric`. Only successful answers update it. A new process clears it. It is intentionally not persisted to disk.

## Security and trust

The prototype reads a local CSV and does not execute user text, make network requests, or accept prompts as code. The source URL is display-only. The dataset itself is trusted project input; a production ingestion system would need validation, provenance, versioning, and access controls.
