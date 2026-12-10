# Contributions

Each row links a person to the artifact they built and to the pull request that merged it. The pull request description names the issue it closes, and the pull request page shows who reviewed it. Reviews follow a fixed rotation, so every member reviewed work in every phase:

| Phase | Sankeerth is reviewed by | Manik by | SriLakshmi by | Deepesh by |
|---|---|---|---|---|
| 1 | SriLakshmi | Sankeerth | Deepesh | Manik |
| 2 and 3 | Manik | SriLakshmi | Deepesh | Sankeerth |

Pull requests are found by their branch, for example `design/erd-and-3nf`. The links below open the pull request list filtered to that branch.

## Phase 1: relational modeling and ingestion

| Person | Artifact | Files | Pull request | Reviewer |
|---|---|---|---|---|
| Sankeerth | ERD, functional dependencies and 3NF note | `docs/erd.md`, `docs/erd.png`, `docs/design_note.md` | [design/erd-and-3nf](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/pulls?q=is%3Apr+head%3Adesign%2Ferd-and-3nf) | SriLakshmi |
| Manik | DDL with constraints, and setup files | `schema.sql`, `requirements.txt`, `.env.example`, `.gitignore` | [schema/ddl-constraints](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/pulls?q=is%3Apr+head%3Aschema%2Fddl-constraints) | Sankeerth |
| Deepesh | Validated, transactional, rerunnable ingestion | `src/ingest_data.py`, `docs/evidence/run1_ingest.txt`, `docs/evidence/run2_ingest.txt`, `docs/design_note.pdf` | [ingest/load-pipeline](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/pulls?q=is%3Apr+head%3Aingest%2Fload-pipeline) | Manik |
| SriLakshmi | Verification checks and two-run evidence | `src/verify_ingestion.py`, `docs/evidence/run1_verify.txt`, `docs/evidence/run2_verify.txt` | [verify/checks-and-evidence](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/pulls?q=is%3Apr+head%3Averify%2Fchecks-and-evidence) | Deepesh |

## Phase 2: analytical SQL and automated quality

| Person | Artifact | Files | Pull request | Reviewer |
|---|---|---|---|---|
| Sankeerth | dbt sources, staging views and star schema | `dbt_project/` models and sources | [dbt/star-schema-models](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/pulls?q=is%3Apr+head%3Adbt%2Fstar-schema-models) | Manik |
| Manik | CI workflow and fixture | `.github/workflows/ci.yml`, `data/fixture/` | [ci/workflow-and-fixture](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/pulls?q=is%3Apr+head%3Aci%2Fworkflow-and-fixture) | SriLakshmi |
| SriLakshmi | dbt data tests | `dbt_project/models/marts/_marts.yml`, `dbt_project/tests/` | [dbt/tests](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/pulls?q=is%3Apr+head%3Adbt%2Ftests) | Deepesh |
| Deepesh | Analytical SQL, SQL linting, performance script | `sql/`, `.sqlfluff` | [sql/queries-and-performance](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/pulls?q=is%3Apr+head%3Asql%2Fqueries-and-performance) | Sankeerth |
| Sankeerth | Star schema documentation | `docs/star_schema.md`, `docs/star_schema.png` | [docs/star-schema](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/pulls?q=is%3Apr+head%3Adocs%2Fstar-schema) | Manik |
| Manik | Setup and CI documentation, AI usage | `README.md`, `docs/AI_USAGE.md` | [docs/setup-and-ci](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/pulls?q=is%3Apr+head%3Adocs%2Fsetup-and-ci) | SriLakshmi |
| SriLakshmi | Test evidence and the deliberate-failure case | `docs/evidence/phase2/dbt_build*.txt`, `README.md` | [docs/test-evidence](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/pulls?q=is%3Apr+head%3Adocs%2Ftest-evidence) | Deepesh |
| Deepesh | Performance note and query documentation | `docs/performance_note.md`, `docs/evidence/phase2/` | [docs/queries-and-performance](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/pulls?q=is%3Apr+head%3Adocs%2Fqueries-and-performance) | Sankeerth |

## Phase 3: application and delivery

| Person | Artifact | Files | Pull request | Reviewer |
|---|---|---|---|---|
| Sankeerth | Read-only role, settings and connection pool | `db/create_reader_role.sql`, `app/config.py`, `app/database.py`, `requirements.txt`, `.env.example`, `.gitignore` | [app/database-access-from-main](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/pulls?q=is%3Apr+head%3Aapp%2Fdatabase-access-from-main) | Manik |
| Manik | Analytical endpoints, validation and error handling | `app/queries.py`, `app/schemas.py`, `app/main.py` | [app/api-endpoints](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/pulls?q=is%3Apr+head%3Aapp%2Fapi-endpoints) | SriLakshmi |
| SriLakshmi | API tests and the app-tests workflow | `tests/`, `.github/workflows/app-tests.yml` | [app/tests-and-ci](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/pulls?q=is%3Apr+head%3Aapp%2Ftests-and-ci) | Deepesh |
| Deepesh | Render settings, example-capture script, deployment guide | `render.yaml`, `scripts/`, `docs/deployment.md` | [deploy/config-and-guide](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/pulls?q=is%3Apr+head%3Adeploy%2Fconfig-and-guide) | Sankeerth |
| Sankeerth | Architecture, schemas, roles and security documentation; build and load of the hosted database | `docs/architecture.md`, `docs/architecture.png`, `README.md` | [docs/architecture-and-roles](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/pulls?q=is%3Apr+head%3Adocs%2Farchitecture-and-roles) | Manik |
| Manik | API examples and screenshots (local and deployed), OpenAPI export; AI usage; creation and checking of the Render service | `docs/evidence/phase3/api_examples*.txt`, `docs/evidence/phase3/openapi.json`, `docs/screenshots/`, `docs/AI_USAGE.md`, `README.md` | [docs/api-examples](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/pulls?q=is%3Apr+head%3Adocs%2Fapi-examples) | SriLakshmi |
| SriLakshmi | Test and TLS evidence, local-run and test documentation, limitations | `docs/evidence/phase3/pytest_output.txt`, `docs/evidence/phase3/tls_check.txt`, `README.md` | [docs/test-evidence-and-limits](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/pulls?q=is%3Apr+head%3Adocs%2Ftest-evidence-and-limits) | Deepesh |
| Deepesh | Deployed service section, findings, contributions record | `README.md`, `docs/contributions.md` | [docs/deployment-findings-contributions](https://github.com/Sankeerth-01/EAS-550-DMQL-Group-Project/pulls?q=is%3Apr+head%3Adocs%2Fdeployment-findings-contributions) | Sankeerth |

## Direct commit to main

One commit reached `main` without a pull request: `c6eb080` (December 7), which added `.github/workflows/app-tests.yml`. It was committed from GitHub's upload page with the option "Commit directly to the main branch" selected by mistake. The same file is listed in SriLakshmi's Phase 3 row because it is her work; her pull request (app/tests-and-ci, #34) ran with it and was reviewed and merged in the usual way. The history was not rewritten. Every other change reached `main` through a merged pull request.

## Weekly integration notes

Short notes on what was merged each week, taken from the repository's merge history (dates are merge dates).

| Week | Integrated |
|---|---|
| Nov 9 to 15 | Nov 13: schema and constraints (#4), ingestion (#6), verification checks (#8) and two README location fixes (#9, #10). Nov 15: AI usage summary (#11). Phase 1 was submitted. |
| Nov 23 to 29 | Nov 28: dbt staging views and star schema (#13), CI workflow and fixture (#15). |
| Nov 30 to Dec 6 | Nov 30: dbt data tests (#17), analytical SQL and performance script (#19). Dec 1: star schema documentation (#21), setup and CI documentation (#23), test evidence (#25), performance note (#27), AI prompt summaries (#28); Phase 2 was submitted. Dec 5 and 6: read-only database access (#30) and the API endpoints (#32). |
| Dec 7 to 13 | Dec 7: API tests and the second workflow (#34), Render settings and deployment guide (#36). Dec 9: architecture, schemas and roles (#38); the hosted database was built and loaded, and the Render service was created and checked by hand. Dec 10: API examples, screenshots and AI usage (#40). The test evidence and this record followed, then the final checks, the tag `phase3-final` and the video. |
