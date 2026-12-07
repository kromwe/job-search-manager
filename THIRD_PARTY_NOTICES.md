# Third-party notices and release license review

Original application code is MIT. The release distributes source only; dependencies are installed separately and retain their own licenses. This is an engineering review, not legal certification.

## Verified inventory

Reviewed both inventory artifacts from [GitHub Actions run 47868213513](https://github.com/kromwe/job-search-manager/actions/runs/47868213513), commit febcb4f09af32968ec86b0af1a7f926cfb3c3ddc, on 2026-12-07. Core plus development inventory: 18 packages; optional configuration: 27 packages. Versions are an audited Linux/Python 3.11 snapshot, not a lockfile or guarantee of other platforms.

| Package | Version | Reported license (normalized) | Optional-only |
|---|---|---|---|
| annotated-types | 0.8.0 | MIT | Yes |
| beautifulsoup4 | 4.15.0 | MIT | No |
| certifi | 2026.11.20 | MPL-2.0 | No |
| cffi | 2.1.1 | MIT-0 | Yes |
| charset-normalizer | 3.5.3 | MIT | No |
| curl_cffi | 0.17.0 | MIT | Yes |
| defusedxml | 0.7.1 | PSF | No |
| idna | 3.21 | BSD-3-Clause | No |
| markdownify | 1.2.4 | MIT | Yes |
| numpy | 2.4.6 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | No |
| pandas | 2.3.3 | BSD-3-Clause; bundled component notices including Apache-2.0 | No |
| pillow | 13.0.0 | MIT-CMU | No |
| pycparser | 3.12 | BSD-3-Clause | Yes |
| pydantic | 2.14.4 | MIT | Yes |
| pydantic_core | 2.50.5 | MIT | Yes |
| pypdf | 7.3.0 | BSD-3-Clause | No |
| python-dateutil | 4.0.0 | BSD-3-Clause | No |
| python-jobspy | 1.5.0 | MIT | Yes |
| pytz | 2026.6 | MIT | No |
| reportlab | 5.1.3 | BSD | No |
| requests | 2.34.2 | Apache-2.0 | No |
| setuptools | 79.0.1 | MIT (upstream verification; metadata UNKNOWN) | No |
| soupsieve | 4.1.4 | MIT | No |
| typing-inspection | 0.4.5 | MIT | Yes |
| typing_extensions | 4.16.0 | PSF-2.0 | No |
| tzdata | 2026.6 | Apache-2.0 | No |
| urllib3 | 2.8.0 | MIT | No |

Setuptools exception verified against [upstream LICENSE at v79.0.1](https://github.com/pypa/setuptools/blob/v79.0.1/LICENSE). No unresolved package-level metadata exceptions or GPL/AGPL entries were identified in these inventories.

## Distribution obligations

Preserve applicable copyright, license and attribution notices if redistributing dependencies. Apache-2.0 NOTICE requirements and MPL-2.0 covered-source obligations apply where relevant. Native libraries bundled within wheels may carry additional notices; package-level metadata is not a complete component-level audit. A future bundled executable requires a separate review. Provider terms remain separate.

Conclusion: no package-level license blocker identified for the current source-only MIT release. Reassess on dependency or distribution changes.
