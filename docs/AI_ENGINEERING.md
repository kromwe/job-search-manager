# Human-directed AI-assisted engineering

This project demonstrates practical use of AI as a software engineering collaborator, not an AI-powered hiring system. The maintainer defined the problem and requirements, directed iterative implementation, evaluated results, identified defects and requested improvements. AI tools assisted with code generation, debugging, documentation and test development.

## Engineering case study

| Problem | Design response |
|---|---|
| Repeated manual searches | Multi-provider discovery |
| Slow or interrupted searches | Concurrent workers and persisted search state |
| Duplicate listings | Normalization and deduplication |
| Weak qualification matches | Local résumé evidence and review flags |
| Repeated applications | Persistent application decisions |
| Difficult-to-read reports | Structured, escaped descriptions |
| Personal information in a private tool | Separate public edition and local data storage |
| Dependency and provider risks | Opt-in integrations and automated security checks |

The workflow emphasizes human review, explicit acceptance criteria, regression testing and honest reporting of unexecuted checks. AI-generated code is not assumed correct or secure. The application itself uses deterministic matching and does not require a paid AI API.
