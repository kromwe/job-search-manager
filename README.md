# Job Search Manager

**Human-directed AI-assisted engineering | Python automation | Local-first application**

[![Offline tests](https://github.com/kromwe/job-search-manager/actions/workflows/tests.yml/badge.svg)](https://github.com/kromwe/job-search-manager/actions/workflows/tests.yml)
[![Security and license inventory](https://github.com/kromwe/job-search-manager/actions/workflows/security.yml/badge.svg)](https://github.com/kromwe/job-search-manager/actions/workflows/security.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Version:** 1.0.0 — automated validation and source-only license review completed; [official GitHub release published](https://github.com/kromwe/job-search-manager/releases/tag/v1.0.0). Native macOS GUI and live provider testing have not been performed against this build.

A desktop automation platform for discovering US remote, permanent full-time IT jobs, evaluating résumé evidence and tracking applications. Built to reduce repetitive manual searches while keeping candidate data local.

## Highlights

- Concurrent multi-provider discovery with diagnostics and recovery.
- Normalization, deduplication and SQLite persistence.
- Local PDF résumé matching with qualification review flags.
- Interactive HTML reports and persistent application tracking.
- Automated offline tests, vulnerability auditing, license inventory and secret scanning.

## Engineering approach

The maintainer directed requirements, evaluated implementation choices, identified defects and tested iterative improvements using AI-assisted development. AI helped generate and revise code; the application itself uses deterministic local matching and requires no paid AI API.

| Engineering challenge | Solution |
|---|---|
| Slow or interrupted searches | Concurrent workers and persisted state |
| Duplicate postings | Normalization and deduplication |
| Irrelevant results | Résumé evidence and configurable thresholds |
| Repeated applications | Persistent application decisions |
| Privacy and security | Local processing, loopback tracking and automated scans |

## Quick start

Python 3.10+ with Tkinter; macOS is the original target.

```sh
git clone https://github.com/kromwe/job-search-manager.git
cd job-search-manager
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python job_search_gui.py
```

Choose a text-based PDF résumé, select job categories, optionally enter your US state and start Quick Search. Review the report before applying. Keep the GUI running to persist application decisions.

## Architecture

```mermaid
flowchart TD
 GUI[Tkinter GUI] --> Engine[Search engine]
 Engine --> Workers[Concurrent provider workers]
 Workers --> DB[(SQLite)]
 PDF[Local résumé PDF] --> Matching[Evidence matching]
 DB --> Matching
 Matching --> Reports[HTML and CSV]
 Reports --> Tracker[Loopback application tracker]
 Tracker --> DB
```

**Technologies:** Python, Tkinter, SQLite, HTTP APIs, HTML, CSS, JavaScript, GitHub Actions.

## Documentation

- [User guide](docs/USER_GUIDE.md)
- [Architecture](docs/ARCHITECTURE.md)
- [AI-assisted engineering case study](docs/AI_ENGINEERING.md)
- [Testing and release verification](docs/TESTING.md)
- [Security and privacy](SECURITY.md)
- [Provider permissions](PROVIDER_USAGE.md)
- [Third-party notices](THIRD_PARTY_NOTICES.md)
- [Changelog](CHANGELOG.md)

## Testing

```sh
python -m pip install -r requirements-dev.txt
python search_jobs.py --self-test
python -m unittest discover -v
```

Fixtures use fictional candidate data. Live workflow badges above reflect GitHub results, not a guarantee of security or provider availability.

## Privacy, scope and limitations

Default sources are Greenhouse, Lever and Ashby posting APIs. Additional providers are opt-in; JobSpy requires requirements-optional.txt. Use only sources you are authorized to access. Search terms are sent to selected providers; résumé processing is local. Reports and SQLite data are stored locally under ~/Library/Application Support/JobSearchManagerPublic by default (override with JOBSEARCH_DATA). Keep them private.

Matching and eligibility are heuristic. Verify each posting independently. Native macOS GUI and live provider tests are outside the offline suite. No automated applications, international coverage guarantee or independent security certification. See the linked documentation for details.

## License

MIT for original project code; third-party components and provider content remain subject to their own terms.
