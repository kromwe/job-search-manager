# Testing and release verification

Install runtime and development dependencies in a virtual environment, then run:

```sh
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m compileall -q .
python search_jobs.py --self-test
python -m unittest discover -v
```

The offline suite covers classification fixtures, geographic eligibility, fictional multi-page PDF extraction, duplicate records, report generation, qualification gaps, HTML escaping and HTTP application tracking persistence, including rejection of a cross-origin write.

[Offline workflow results](https://github.com/kromwe/job-search-manager/actions/workflows/tests.yml) and [security workflow results](https://github.com/kromwe/job-search-manager/actions/workflows/security.yml) are the authoritative current results. Offline tests were observed passing on commit e32f5fde61eb243896b8f40e9b2bf66db222a4fe. Security checks were still running when this documentation was prepared.

The security workflow audits base and optional dependency sets, produces dependency and license inventories, runs Bandit and scans for secrets. Review findings and licenses before a stable release. Native macOS GUI, live provider coverage and independent penetration testing are not established by these tests. No claim of complete vulnerability or legal compliance is made.
