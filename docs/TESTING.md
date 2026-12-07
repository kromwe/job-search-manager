# Testing and release verification

Install runtime and development dependencies in a virtual environment, then run:

```sh
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m compileall -q .
python search_jobs.py --self-test
python -m unittest discover -v
```

The offline suite covers classification fixtures, geographic eligibility, fictional multi-page PDF extraction, duplicate records, report generation, qualification gaps, HTML escaping and HTTP application tracking persistence, including rejection of a cross-origin write.

[Offline workflow results](https://github.com/kromwe/job-search-manager/actions/workflows/tests.yml) and [security workflow results](https://github.com/kromwe/job-search-manager/actions/workflows/security.yml) are the authoritative current results. Offline tests were observed passing on commit e32f5fde61eb243896b8f40e9b2bf66db222a4fe. Security and offline tests subsequently passed on commit 7abb07898dd06587ebaa8d6bdda0cd0b8371a370 (runs 47860738391 and 47860738383). Both dependency sets passed pip-audit; Gitleaks passed; Bandit reported zero medium/high and 21 low-severity findings. The subsequent low-severity review and source-only license review were completed; see SECURITY.md and THIRD_PARTY_NOTICES.md.

The security workflow audits base and optional dependency sets, produces dependency and license inventories, runs Bandit and scans for secrets. Review findings and licenses before a stable release. Native macOS GUI, live provider coverage and independent penetration testing are not established by these tests. No claim of complete vulnerability or legal compliance is made.

## v1.0.0 final code baseline

On 2026-12-07 commit 1f65a7049625dd8f4ea76964ead6d4136105da35 passed [offline tests](https://github.com/kromwe/job-search-manager/actions/runs/47870374254) and [security and license inventory](https://github.com/kromwe/job-search-manager/actions/runs/47870374225). Eight Dependabot updates merged; pandas 3.x deferred. Native macOS GUI and live provider tests remain unperformed for this build. The release tag v1.0.0 points to commit 78b1e84fc5df8b723e5f44486de28268014f6473, which passed both workflows before publication on 2026-12-07.
