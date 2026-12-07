# Architecture

```mermaid
flowchart TD
 GUI[Tkinter GUI] --> Engine[Search orchestration]
 Engine --> Workers[Provider subprocesses]
 Workers --> Normalize[Normalization and deduplication]
 Normalize --> DB[(Local SQLite)]
 PDF[User PDF] --> Match[Local evidence matching]
 DB --> Match
 Match --> Report[HTML and CSV reports]
 Report --> Tracker[Loopback HTTP tracker]
 Tracker --> DB
```

| Module | Responsibility |
|---|---|
| job_search_gui.py | Configuration, subprocess lifecycle, progress and report access |
| search_jobs.py | Search orchestration, persistence, filtering and reports |
| providers.py | Provider adapters, normalization and discovery |
| matching.py | PDF extraction and local qualification evidence |
| description_format.py | Readable escaped job descriptions |
| tracking.py | Local HTTP report access and persistent application decisions |

Design choices: provider failures are isolated from other discovery work; persisted jobs support recovery and re-matching; the résumé stays local; reports are generated for browser review. The loopback tracker is not a hosted multi-user service. See [security](../SECURITY.md) for trust boundaries and limitations.

Tradeoffs: heuristic matching is explainable and inexpensive but can miss synonyms or misread mandatory requirements. Broad provider coverage increases rate-limit and terms-of-use risks. Optional integrations are not enabled by default.
