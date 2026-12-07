# User guide

## Install

Use Python 3.10 or later with Tkinter. macOS is the original target. From a terminal:

```sh
git clone https://github.com/kromwe/job-search-manager.git
cd job-search-manager
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python job_search_gui.py
```

If Tkinter is missing, install a Python distribution with Tk support. On macOS, the supplied command scripts are another option.

## First search

1. Choose a text-based PDF résumé (not a scanned image).
2. Select relevant IT job categories and optionally enter your US state as a full name.
3. Set posting age. In Advanced, choose providers, results per query, minimum annual salary and minimum match score.
4. Start Quick Search to check the configuration, then Find Jobs for a broader search.
5. Review the log for provider errors and résumé matching progress.
6. Open the report and review requirements, gaps and original job links before applying.

Default providers are Greenhouse, Lever and Ashby. Additional sources are opt-in and require authorization; see [provider usage](../PROVIDER_USAGE.md). Optional JobSpy support requires installing requirements-optional.txt.

## Search controls

| Control | Purpose |
|---|---|
| Find Jobs | Start a new search |
| Quick Search | Smaller discovery run |
| Resume Search | Retry unfinished search work |
| Stop | Interrupt the current search |
| View Results So Far | Open available interim report |
| Previous Results | Browse saved reports |
| Re-match Saved Jobs | Re-evaluate collected listings |
| Manage Employers | Edit local employer configuration |
| Application History | Review saved application decisions |

Keep the desktop GUI running when marking applications in the browser. Applied and Not Interested decisions persist locally. Matching is heuristic, not a hiring prediction. Verify eligibility, salary, posting freshness and employment terms independently.

## Local data and troubleshooting

The default data directory is ~/Library/Application Support/JobSearchManagerPublic; JOBSEARCH_DATA overrides it. Reports, settings and SQLite data may contain private information. Do not commit them. Back up the directory before deleting or migrating data. Use Advanced to open the data folder on macOS. If a provider fails, review diagnostics, verify permission and configuration, and retry later rather than bypassing access restrictions. Use python search_jobs.py --help for CLI options.
