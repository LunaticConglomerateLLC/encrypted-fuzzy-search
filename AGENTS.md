# Agent guidance for Encrypted Fuzzy Search (EFS)

This file is the working contract for coding agents. Keep it short; procedures live in linked documents. If this file and the code disagree, fix one of them in the same change.

## 1. Project context

EFS is a Java library (Java 21 bytecode, Kotlin-consumable) for searching fields stored as ciphertext. It derives keyed search tokens so a database can return candidate records without holding plaintext search values; the application decrypts and verifies candidates before returning results.

**Status: unvalidated development baseline heading to v1.0.0.** Imported code is not production-ready. Nothing is a supported production configuration until the architecture decision (issue #9), the security evaluation (P0/E3/E4, issue #2) and the independent methodology review (issue #8) say so and the owner approves.

Known evidence so far (`research/FINDINGS-E1-E2.md`): persistent n-gram retrieval is not a credible default; persistent deletion indexing is fast but amplifies storage and its leakage is unevaluated; in-process search and decrypt-scan remain viable. Treat these as inputs, not conclusions.

**Security objectives and limits.** Protect field contents at rest and keep tenants and keys isolated. EFS does not promise zero-leakage search: protected indexes can reveal equality, frequency, overlap, candidate sets and access patterns. Never describe a configuration as secure because an attack failed.

**Modules** (root Gradle build, `settings.gradle.kts`). Maven group `com.wearelunatic`, artifact IDs `efs-<module>`, Java packages under `com.wearelunatic.efs` (ADR 0001):

| Module | Responsibility |
| --- | --- |
| `crypto-core` | Authenticated field encryption, key derivation, blind-index primitives |
| `language-core` | Text normalization, script handling, language variants |
| `search-core` | Search API, strategies, candidate planning, scoring, leakage policy |
| `postgres-adapter` | PostgreSQL storage for protected tokens (adapter only) |

Standalone builds outside the library build and never published: `research/` (benchmarks and correctness experiments), `kotlin-interop/` (Kotlin consumer check). Attack tooling and detailed attack results are private and must not be committed.

Layers to keep separate: cryptographic primitives and key management; text normalization; search API and completeness contracts; candidate retrieval; index placement; final verification and scoring; storage adapters; framework integrations.

## 2. Workflow

GitHub is the system of record: issues, the "EFS v1.0.0" Project (Backlog, Ready, In Progress, In Review, Done) and the `v1.0.0` milestone.

1. Find or create the issue. Avoid micro-issues and speculative work.
2. Read requirements, dependencies and acceptance criteria; write a short plan in the issue or PR.
3. Branch from `main`: `<type>/<short-topic>` (for example `docs/agents-md`, `fix/candidate-limit`).
4. Implement with tests; run the checks in section 5.
5. Open a PR that links the issue. The PR title is a Conventional Commit (`type(scope): description`; `!` plus a `BREAKING CHANGE:` footer for breaking changes), because release-please reads it and it may be squash-merged.
6. Review against the issue and the architecture. Label author review as "self-review"; it is not independent approval. Request independent review where this file or the issue requires it.
7. Merge only when required checks and reviews pass. Never bypass branch protection or required reviews.
8. Update docs, ADRs and issue/Project status. Move the issue to Done only with the evidence in section 6.

CI passing is necessary, not sufficient, for security-sensitive changes.

Architecture decisions go in an ADR (`docs/adr/`, index in `docs/adr/README.md`; only `Accepted` records are binding) when they change a module boundary, public API, persisted format, cryptographic construction, supported configuration, completeness contract, dependency policy, or release/publication process. Proposed ADRs need owner approval before the change that depends on them merges.

## 3. Engineering standards

- **Java/Kotlin.** Public API is Java-first and must be pleasant from Kotlin: no checked-exception-only error paths that Kotlin callers cannot handle, no unmarked nullable returns (document nullness or return `Optional`/empty results), SAM-friendly interfaces. `kotlin-interop/` must keep compiling.
- **Boundaries.** The core stays framework-independent. PostgreSQL, ICU4J, Kuromoji, Spring Boot and similar dependencies stay out of the minimal core. SQL types and `SQLException` must not appear in public search APIs.
- **Dependencies.** Prefer the JDK. Add a dependency only with a stated reason; pin versions; keep it in the narrowest module. The dependency audit (OWASP Dependency-Check, CVSS gate 7.0) must stay green.
- **API compatibility.** Treat anything public as a compatibility promise once v1.0.0 ships. Before then, still avoid gratuitous churn and record breaking changes in the PR.
- **Cryptography.** Use JCA primitives; do not write ciphers or MACs. No custom constructions without an ADR and review. Compare secrets in constant time, zero or avoid retaining key material, use random nonces from `SecureRandom`, bind ciphertext to context where the design requires it. Keys for different tenants, fields and index purposes must be derived with distinct, domain-separated contexts.
- **Errors and logging.** Never log plaintext values, keys, tokens or ciphertext. Fail closed on authentication failure. Exceptions must not echo sensitive input. Public error types belong to EFS, not to a storage driver.
- **Performance and memory.** Report candidate-retrieval latency separately from full ciphertext-to-result latency. State dataset, scale, hardware, heap and what is excluded. Do not claim a speedup without a reproducible measurement.
- **Tests.** Behavior changes need tests; compile with `-Xlint:all -Werror`; module line coverage must stay at or above 90%. Tests must be deterministic (fixed seeds) and must not depend on network access, except the disposable PostgreSQL container. Add regression tests for every defect.

## 4. Security rules

1. Never invent or imply a cryptographic security guarantee. Describe leakage that exists.
2. Never introduce plaintext persistence (logs, caches, fixtures, temp files, indexes) unintentionally.
3. Never weaken key isolation or tenant isolation; add a test when touching scope derivation.
4. Never add a searchable representation without evaluating and documenting its leakage first.
5. Never change a completeness guarantee silently. Candidate limits, short strings and truncation must surface through the result metadata.
6. Never commit credentials, private attack tooling, raw datasets or sensitive experimental results. `research/data/` and `research/results/` are git-ignored; keep them that way.
7. Do not treat the absence of a successful attack as evidence of security.

## 5. Build and verify

Prerequisites: JDK 21 or newer (CI runs 21 and 25), Docker Compose v2. Always use the wrapper.

```sh
docker compose -f compose.test.yaml up --detach --wait   # disposable PostgreSQL on 127.0.0.1:54329
./gradlew --no-daemon spotlessApply                      # format Java, Gradle files, Markdown, workflow YAML
./gradlew --no-daemon clean check                        # format check, compile, tests, PostgreSQL functional tests, coverage
docker compose -f compose.test.yaml down --volumes --remove-orphans
(cd kotlin-interop && ../gradlew test)                   # Kotlin consumer check (also run by CI)
./gradlew cyclonedxBom                                   # SBOM
```

Focused runs: `./gradlew :postgres-adapter:test` (unit), `./gradlew :postgres-adapter:functionalTest` (needs the Compose database). `dependencyCheckAnalyze` needs an `NVD_API_KEY`; do not commit one.

CI (`.github/workflows/ci.yml`) runs `clean check` on JDK 21 and 25 with a PostgreSQL service. A second job builds `kotlin-interop/` and `research/`, and the documentation workflow builds and link-checks the site under its base path. CI does not build release artifacts. The production documentation deploy workflow is manual or release-called only and does nothing unless the repository variable `DOCS_DEPLOY_ENABLED` is `true`; inherited release and publication automation is not enabled. Do not add workflows that publish, tag, or hold publishing credentials without approval, and keep workflow permissions least-privilege (`contents: read` by default).

## 6. Autonomy

You may, without asking: investigate and fix defects; add tests; fix CI; prepare PRs and issues; improve documentation; refactor inside the approved architecture; maintain the Project and milestone; run approved experiments; prepare release infrastructure that does not publish.

You must get **owner approval** before: accepting security-risk thresholds or supported configurations; major architectural decisions or security tradeoffs; changes to the accepted Maven coordinates or public namespace; changes needing the owner's credentials or external accounts (Cloudflare, Sonatype, GPG keys, DNS); publishing Maven artifacts or the production documentation site; creating a release or tag; destructive repository operations (force-push, history rewrite, deleting branches or repositories).

**Stop and escalate** when: a result contradicts an approved decision; a security finding is critical or ambiguous; an approval gate blocks the current task (continue other independent work); you cannot satisfy an acceptance criterion without lowering it. Do not lower acceptance criteria to finish.

**Evidence before closing an issue:** the acceptance criteria quoted and checked one by one; the command(s) run with their result; the PR link; any docs/ADR updates; open risks stated. "Tests pass" alone is not evidence for a security or performance claim.

## 7. Documentation

- Write for application developers, not for agents or release notes. Cover purpose and boundaries, supported behavior, leakage limits, setup, integration, examples, operations and how to read benchmarks. Mark experimental, opt-in and unsupported features plainly.
- Verify API names, commands, configuration and compatibility claims against current source, tests and accepted ADRs. Do not imply guarantees the implementation lacks.
- No issue numbers or internal planning references in published documentation. Do not publish private attack research.
- Examples must compile or be covered by tests where practical. When a documentation site exists, build it with strict validation in CI so broken navigation and links fail.
- Review human-facing prose with the `humanizer` skill when available; keep a neutral reference tone.
- The project site belongs under `https://wearelunatic.com/encrypted-fuzzy-search/`; never take over the root domain. A Worker already serves that path, configured by the committed `wrangler.jsonc` (once the site PR lands). Reuse that configuration; do not create a second one, and do not change Cloudflare routes, DNS or deployed Workers without owner approval (ADR 0002).
