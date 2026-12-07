# Changelog

## 1.0.0
- Separate public data directory and explicit résumé selection.
- Optional US state and neutral qualification review flags.
- Removed personal résumé and candidate profile; fictional regression fixtures.
- Preserved provider integrations, formatted reports and local application tracking.
- Added offline CI configuration and security documentation.
- Removed obsolete private-version CLI and scoring pipeline, renamed engine, expanded ignore rules and closed SQLite connections after use.

### Security hardening
- Default to public posting APIs; make other provider groups opt-in.
- Separate optional scraping dependencies; constrain dependency versions and raise PDF parser minimum.
- Add CI vulnerability, license inventory, source and secret scanning and Dependabot.

### Release validation
- Harden XML parsing and parameterize database queries.
- Explicit GUI validation and fixed macOS executable paths.
- Update eight dependencies/actions; retain pandas 2.x to avoid a major migration.
- Document low-severity findings and dependency licensing.
- Native macOS GUI and live provider testing are not part of final automated validation.

- Offline tests and security workflows passed on commit 1f65a7049625dd8f4ea76964ead6d4136105da35 (runs 47870374254 and 47870374225).
- Source-only dependency license review documented in THIRD_PARTY_NOTICES.md.
