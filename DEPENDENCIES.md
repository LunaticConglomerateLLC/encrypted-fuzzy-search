# Dependency and license policy

The project is licensed under Apache-2.0. Keep runtime, test, build, and release dependencies open source and compatible with that license.

## Default allowlist

Dependencies using Apache-2.0, MIT, BSD-2-Clause, BSD-3-Clause, ISC, 0BSD, EPL-2.0, or Unicode-3.0 may be used after checking the exact license and version. EPL-2.0 and Unicode-3.0 are permitted for build and test tooling as well as runtime dependencies.

Do not add proprietary, commercial-only, source-available, or non-commercial dependencies. Licenses outside the allowlist, including copyleft licenses, require explicit review before adoption. Apply the same review to transitive dependencies.

## Current module dependencies

- `postgres-adapter`: PostgreSQL JDBC driver (`org.postgresql:postgresql:42.7.13`) at runtime to implement the JDBC adapter. The driver is licensed under BSD-2-Clause; tests use only the standard JDBC API and the same runtime driver.
- `spring-boot-starter`: Spring Boot auto-configuration (`org.springframework.boot:spring-boot-autoconfigure:4.1.1`) at runtime, licensed under Apache-2.0. Spring Boot Test (`spring-boot-test:4.1.1`) and AssertJ (`assertj-core:3.27.7`) are test-only dependencies, both Apache-2.0. The Kotlin Gradle plugin (`2.4.21`, Apache-2.0) compiles the Kotlin consumer integration test and also adds Kotlin standard library `2.4.21` to the starter's published dependency graph.
- Kotlin build tools: the starter aligns Kotlin dependencies in its ABI compatibility, build-tools API, compiler, and Klib commonizer classpaths to `2.4.21`. Without this build-only override, the plugin selects ABI compiler `2.4.0` and compiler-side `kotlin-reflect:1.6.10`. The `verifyKotlinBuildToolDependencies` check rejects older or unresolved Kotlin tool dependencies. This does not change published runtime dependencies or exclude these tools from the security audit.
- `language-core`: ICU4J (`com.ibm.icu:icu4j:78.3`) at runtime for deterministic, language-profiled Unicode transliteration, and Lucene Kuromoji (`org.apache.lucene:lucene-analysis-kuromoji:10.5.2`) for optional Japanese segmentation. ICU4J is licensed under Unicode-3.0; Lucene is Apache-2.0. Transform profiles pin provider versions as part of persisted transform identifiers.
- Benchmark tooling: JMH (`jmh-core` and `jmh-generator-annprocess`, `1.37`) declares GPLv2 with the Classpath exception. It is confined to the unpublished benchmark module. This license is outside the default allowlist and requires an explicit project-policy review; exclusion from publication is not itself a license approval.
- Publication tooling: Gradle Maven Publish Plugin (`com.vanniktech.maven.publish:0.37.0`, Apache-2.0) generates and stages the five library publications. It is a build dependency, not a library runtime dependency.
- Documentation build: MkDocs (`1.6.1`, BSD-2-Clause), MkDocs Material (`9.8.1`, MIT), and PyMdown Extensions (`12.3`, MIT) are pinned in `docs/requirements.txt`. They are documentation-only tools and are not runtime dependencies of the Java library.

## Review expectations

- Record the purpose of each new runtime dependency and prefer the JDK or existing modules when practical.
- Review maintenance activity, known vulnerabilities, transitive dependencies, and license metadata.
- Keep dependency versions reproducible and run vulnerability and license checks in CI.
- Generate an SBOM when supported by the chosen CI tooling.
- Pull requests are checked against the SPDX allowlist with GitHub's dependency review. GitHub may report a dependency with unknown license metadata without failing the check; manually verify unknown or ambiguous licenses before merge. Build plugins and workflow actions also require manual license/version review because dependency review may not enumerate them as project dependencies.
- A weekly OWASP Dependency-Check workflow uses `dependencyCheckAggregate` to scan the multi-project build, including test dependencies, and publishes HTML/JSON reports with a CycloneDX SBOM. Run this task with `--no-parallel`: plugin 13.0.0 resolves configurations across projects, which fails with Gradle 9 parallel project execution ([upstream issue](https://github.com/dependency-check/dependency-check-gradle/issues/462)). Other build tasks retain parallel execution. Configure the optional `NVD_API_KEY` Actions secret to improve NVD update throughput; audit reports fail on CVSS 7.0 or higher. Inspect report coordinates as well as the job result: a root-only `dependencyCheckAnalyze` report does not establish coverage of the library modules. Build plugins, workflow actions, and documentation tools still require separate review.
