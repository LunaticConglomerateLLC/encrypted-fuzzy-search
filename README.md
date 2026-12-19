# Encrypted Fuzzy Search

> **Status: preparing v1.0.0.** This repository is the first official release line; earlier v0.x-v4.x numbers were internal experiments and are not releases. The supported v1 path is authenticated field encryption, exact blind indexes, and fuzzy matching done by decrypting and verifying candidates in the application. Persistent fuzzy candidate indexes (n-gram 2+3, deletion r=1/r=2) are experimental and opt-in: not supported, not a default, no confidentiality claim, not production-eligible. The architecture decision (issue #9) and the independent review (issue #8) are not complete, and no production security claim is made.

Encrypted Fuzzy Search (EFS) is a Java-first library for applications that need to search fields stored as ciphertext. It creates keyed search tokens so a database can find candidate records without storing plaintext search values or raw character grams. The application decrypts and checks those candidates before returning matches.

EFS is in preparation for its first stable release, and its APIs may still change. It covers field encryption, protected indexes, PostgreSQL integration, multilingual normalization and benchmarking. See [THREAT_MODEL.md](THREAT_MODEL.md) for the attacker models and evidence, and [docs/status.md](docs/status.md) for the current limits.

## What the library provides

Supported v1 path:

- Authenticated (AEAD) encryption for application fields, with key separation and versioning.
- Exact blind indexes for equality lookup.
- Fuzzy matching by decrypting and verifying candidates in the application (decrypt-scan baseline), with authorized verification and ranking only.
- Explicit search contracts with completeness metadata.
- Unicode normalization, and a framework-independent core with PostgreSQL as the first storage adapter (the adapter is not a mandatory architectural dependency).

Experimental and opt-in, with no confidentiality claim:

- Persistent fuzzy candidate indexes: n-gram 2+3, deletion r=1, deletion r=2. They are not default, not supported and not production-eligible.
- Experimental final-scoring profiles, caller-supplied aliases, explicitly selected transliteration providers and isotonic score calibration (outside the production allowlist).

N-gram indexing is not a confidentiality mechanism for low-entropy personal-name fields. Deletion r=1 remains a candidate only: it is insertion-vulnerable, its leakage profile is uncharacterized, and it amplifies storage substantially (about 160x at 1M full names in the evaluation).

## Security evaluation

The E3/E4 evaluation (issue #2) measured recovery against public name lists, not production approval. The strongest supported wording is **"not falsified under named attacks in this evaluation"**:

- Dictionary matching recovered in-dictionary values for every algorithm (top-1: n-gram 0.68-0.79, deletion r=1 0.05-0.15, exact control 0.00-0.10, frequency baseline 0.01-0.10 across fields).
- Chosen-plaintext insertion decoding was the strongest attack for every algorithm, including the exact-index control (n-gram 1.000, deletion r=1 0.74-0.90, exact 0.65-0.83).
- Out-of-dictionary values had no exact recovery by the tested attacks, but partial string leakage was observed; this is not a guarantee.
- Index-key compromise identifies every in-dictionary record (index-key-only ceiling, not a blind dump). Cross-tenant indexes with different keys showed no token overlap, yet n-gram records were linkable across tenants by posting-frequency signatures.

See [THREAT_MODEL.md](THREAT_MODEL.md) for the assumptions and the evidence index. The Census 2000 dictionary (D3) is excluded from decision evidence because its licence and provenance are unverified.

This project does not promise zero-leakage search. A database containing protected indexes may still reveal equality, frequency, overlap, candidate sets, and access patterns. See [THREAT_MODEL.md](THREAT_MODEL.md) for the current design boundaries.

## Modules

| Module | Responsibility |
| --- | --- |
| `crypto-core` | Authenticated field encryption, key derivation, and protected index primitives |
| `language-core` | Canonical text normalization, script handling, and language transforms |
| `search-core` | Search strategies, candidate planning, scoring, and leakage policy |
| `postgres-adapter` | PostgreSQL persistence and retrieval for protected tokens |
| `spring-boot-starter` | Optional Spring Boot wiring; the core does not depend on Spring |

See [SPRING_BOOT.md](SPRING_BOOT.md) for Spring Boot auto-configuration and Java/Kotlin consumer examples.

The project targets Java 21 bytecode and CI checks it on JDK 21 and 25. The public API is Java-first, with Kotlin interoperability checked in CI. The core does not depend on an application framework.

## Build and test

Prerequisites: JDK 21 or newer and Docker Compose v2. Use the Gradle wrapper so builds use the repository-pinned Gradle version. The full test/check suite uses a disposable local PostgreSQL service:

```sh
docker compose -f compose.test.yaml up --detach --wait
./gradlew --no-daemon clean check
docker compose -f compose.test.yaml down --volumes --remove-orphans
./gradlew cyclonedxBom
```

The Compose database binds only to loopback, uses test-only credentials, and stores data in the disposable container layer. For a failed test run, stop and remove it with the same `docker compose ... down` command.

For focused feedback, run `./gradlew --no-daemon :postgres-adapter:test` for the adapter's unit tests or `./gradlew --no-daemon :postgres-adapter:functionalTest` for its PostgreSQL-backed suite. The functional task requires the Compose database to be running; `check` runs both suites and includes both in the adapter's coverage report.

Tests are required for implementation changes. The project target is at least 90% line coverage per module containing production sources.
CI checks formatting and Java compiler warnings, runs tests on JDK 21 and 25, and enforces the coverage threshold for modules with production code. The dependency audit and release workflow are described in [CONTRIBUTING.md](CONTRIBUTING.md).

## Documentation site

The documentation is Markdown under `docs/`, built with Material for MkDocs (`mkdocs<2`, pinned in `docs/requirements.txt`) and deployed as Cloudflare Workers static assets through `wrangler.jsonc`.

```sh
python3 -m venv .venv-docs && .venv-docs/bin/pip install -r docs/requirements.txt
.venv-docs/bin/mkdocs serve                  # live preview on http://127.0.0.1:8000/encrypted-fuzzy-search/
.venv-docs/bin/mkdocs build --strict         # build into site/ and fail on broken links or navigation
scripts/docs/check_links.sh                  # offline link check of site/ (requires lychee)
npx wrangler@4.148.0 dev --config wrangler.jsonc --port 8787 &   # serve site/ under the production base path
python3 scripts/docs/verify_served_site.py http://127.0.0.1:8787 /encrypted-fuzzy-search/ https://wearelunatic.com/encrypted-fuzzy-search/
```

The `Documentation` workflow runs the same checks on pull requests. Production deployment (`docs-deploy.yml`) is disabled until the repository variable `DOCS_DEPLOY_ENABLED` is `true`; the deployment secrets are described in [docs/adr/0002](docs/adr/0002-documentation-site-and-hosting.md).

## Contributing

Use [Conventional Commits](https://www.conventionalcommits.org/) for commit messages. This keeps the history readable and supports release-please versioning. Add tests with behavior changes, avoid plaintext or secret material in logs and fixtures, and document security or compatibility changes.

See [CONTRIBUTING.md](CONTRIBUTING.md) and [DEPENDENCIES.md](DEPENDENCIES.md) for the current contribution and dependency policies.
See [BENCHMARKING.md](BENCHMARKING.md) for the reproducible corpus and measurement methodology; performance and accuracy thresholds remain open until agreed from empirical baselines.
The [project documentation](https://wearelunatic.com/encrypted-fuzzy-search/) covers installation, usage, architecture, security limits, PostgreSQL integration, and benchmarks. The site publishes the latest merged-revision performance reports.

## License

Licensed under the Apache License, Version 2.0. See [LICENSE](LICENSE).
