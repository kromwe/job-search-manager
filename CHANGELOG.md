# Changelog

## 1.0.0 release candidate
- Separate public data directory and explicit résumé selection.
- Optional US state and neutral qualification review flags.
- Removed personal résumé and candidate profile; fictional regression fixtures.
- Preserved provider integrations, formatted reports and local application tracking.
- Added offline CI configuration and security documentation.
- Removed obsolete private-version CLI and scoring pipeline, renamed engine, expanded ignore rules and closed SQLite connections after use.

### Security hardening candidate
- Default to public posting APIs; make other provider groups opt-in.
- Separate optional scraping dependencies; constrain dependency versions and raise PDF parser minimum.
- Add CI vulnerability, license inventory, source and secret scanning and Dependabot.
