# Job Search Manager — Public Edition

Version 1.0.0 release candidate. A local Python desktop application for discovering US remote, permanent full-time IT jobs, matching them against a candidate's PDF résumé and tracking applications. Developed through human-directed, AI-assisted engineering: requirements, implementation, defect identification, testing and iterative releases. No paid AI API is required; matching is deterministic and local.

## Getting started

Python 3.10+ with Tkinter (macOS is the original target). In a virtual environment, run `python -m pip install -r requirements.txt`, then `python job_search_gui.py`. Choose your own text-based PDF résumé and optionally enter your US state. Select categories and providers. Start with Quick Search. Keep the GUI running to save application decisions in the browser. Find Jobs runs the selected providers; Resume Search retries unfinished work; Re-match Saved Jobs uses previously collected listings. Reports and SQLite data live under `~/Library/Application Support/JobSearchManagerPublic` by default; override with `JOBSEARCH_DATA`. CLI: `python search_jobs.py --help`; set `JOBSEARCH_STATE` for state eligibility. Employer configuration is local `job_boards.json` (Greenhouse, Lever, Ashby lists of company/slug objects and career_sites mapping). Optional search API keys are environment variables, not required.

## Architecture

```mermaid
flowchart TD
 GUI --> Engine
 Engine --> Workers[Concurrent provider subprocesses]
 Workers --> DB[(SQLite)]
 DB --> Matching[Local PDF evidence matching]
 Matching --> Reports[HTML and CSV]
 Reports --> Tracker[Loopback application tracker]
 Tracker --> DB
```

## Limitations

IT categories and US remote permanent employment remain the scope, not a universal international search engine. State and mandatory qualifications are heuristic; verify eligibility yourself. Degree and clearance requirements are review flags, not automatic disqualifiers. Provider access, terms, quotas and data completeness vary; use only sources you are authorized to access. No guarantee of comprehensive or current results. Disable providers that prohibit automated access. Native macOS GUI and live provider tests are not part of the offline test suite. No automated applications. Reports contain third-party listing text and should remain private.

## Tests

Install `requirements-dev.txt` in addition to runtime dependencies. Run `python search_jobs.py --self-test` and `python -m unittest discover -v`. Fixtures generate a fictional PDF in a temporary directory. See SECURITY.md for review scope.

## Employer defaults

Starter boards are illustrative technology employers, not endorsements or verified live integrations. Additional employer boards and career URLs can be configured locally. The app is intentionally scoped to IT roles.

## Provider permissions and security checks

Default searches use the Greenhouse, Lever and Ashby posting APIs only. Additional providers are opt-in; install `requirements-optional.txt` separately for JobSpy. Read [provider usage](PROVIDER_USAGE.md) and [third-party notices](THIRD_PARTY_NOTICES.md). CI generates resolved dependency and license inventories and runs vulnerability, source and secret scans. A resolved inventory is not a reviewed lock file; release requires a successful audit and review. No live dependency audit has passed yet.
