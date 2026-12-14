# ADR 0003: Build, release and publishing model

Status: Proposed. Owner approved continuing preparation (2026-12-12); publication stays disabled until the release-readiness gates and final owner approval.

## Context

The build is a Gradle (9.8.1) multi-module Java 21 project at version `1.0.0-SNAPSHOT`. The first stable release must be exactly `1.0.0`, created only with owner approval. Facts checked on 2026-12-12:

- Sonatype has no official Gradle plugin. OSSRH ended on 2025-06-30. The Central Portal publisher API supports `USER_MANAGED` (validate, then wait for an owner to click Publish) and `AUTOMATIC`. Release artifacts need sources and javadoc jars, PGP signatures and md5/sha1 checksums; the POM needs name, description, url, license, developers and scm. Snapshots are supported only after enabling them for the namespace.
- `com.vanniktech.maven.publish` 0.37.0 requires Gradle 9.0 or newer and is documented as tested up to 9.6.0. It builds sources/javadoc jars, POM and signatures, and defaults to a non-automatic Central release. Behavior on Gradle 9.8.1 and with several modules still needs a dry run. Alternative: `nmcp`, or hand-rolled `maven-publish` + `signing` + an upload step.
- release-please has no `gradle` release type. `simple` with `extra-files` and an `x-release-please-version` marker can maintain the version in `build.gradle.kts`; `release-as: "1.0.0"` forces the first version. Merging the release PR creates the tag and GitHub release. PRs and tags created with `GITHUB_TOKEN` do not trigger other workflows, so a GitHub App or PAT is needed for CI on release PRs.
- GitHub artifact attestations (`actions/attest`) give SLSA build provenance on GitHub; Central does not display them. PGP signing stays mandatory.

## Decision (proposed)

- Publishing plugin: `com.vanniktech.maven.publish`, with automatic release disabled, so every release stops at `VALIDATED` for owner approval in the Portal. Switch to `nmcp` if the plugin fails on Gradle 9.8.1 or multi-module bundling.
- Only modules accepted for v1.0.0 publish; publication is opt-in per module.
- Reproducible archives (`preserveFileTimestamps = false`, `reproducibleFileOrder = true`) and a CI check that two builds produce identical jars.
- release-please: release type `simple`, version marker in `build.gradle.kts`, `release-as: "1.0.0"` removed after the first release, no alpha/beta/RC sequence. Release PR CI runs with a GitHub App token.
- Workflows: separate CI, release-preparation and publish workflows. Publish jobs run only on the tag/release event of the default branch, use a protected environment with required reviewers, and are the only place signing and Central credentials exist. Pull-request workflows have `contents: read` and no secrets. Third-party actions are pinned to commit SHAs.
- Snapshots: not published until the owner enables them for the namespace. Stable releases only through the gated workflow.
- The release workflow is tested without publishing by running it against a local repository (`publishToMavenLocal` plus artifact verification) and with `workflow_dispatch` dry-run mode.

## Consequences

- Needs owner-provided Central account, signing key and GitHub environment configuration.
- Dry runs must confirm the plugin and release-please behaviors marked above before the release workflow is enabled.

## Dry-run findings (2026-12-12, local, nothing uploaded)

- Plugin 0.37.0 applied to all four modules on Gradle 9.8.1 / JDK 25 (Java 21 release target): `publishToMavenLocal` succeeded and produced `.jar`, `-sources.jar`, `-javadoc.jar`, `.pom` and `.module` per module under the `com.wearelunatic` coordinates. Signing was not exercised (no key).
- The plugin registers Central tasks per module, so each module becomes its own deployment and needs its own approval click in the Portal.
- The Javadoc task reports about 100 warnings (missing `@param`/`@return` tags). They do not fail the build now, but public API documentation must be completed before v1.0.0.
- Two consecutive local `clean assemble` runs gave identical jar checksums. This is not yet proof of reproducibility across machines; the explicit archive settings and a CI comparison are still required.

## Single-deployment findings (2026-12-12, from vendor documentation, not yet dry-run)

- The Central Portal upload accepts one zip bundle holding several components laid out in Maven repository format, up to 1 GB. All module artifacts can therefore be validated and published as one deployment with one approval (https://central.sonatype.org/publish/publish-portal-upload/).
- `com.gradleup.nmcp.settings` 1.6.2 aggregates the publications of all modules into a single zip and uploads it with `publishAggregationToCentralPortal`. `publishingType = "USER_MANAGED"` stops at validation so the owner publishes in the Portal. It requires Gradle 8.8 or newer and does not create publications, so the modules still need `maven-publish` and `signing` (or another plugin that creates publications).
- Consequence for the decision: prefer one deployment per release, so a release is all-or-nothing and needs one approval. The open question is whether the vanniktech plugin's publications can be aggregated by nmcp or whether plain `maven-publish` with `signing` and the POM/sources/javadoc configuration is simpler. Resolve it with a local dry run before the publishing configuration is merged. If neither combination works, fall back to one deployment per module.
- Nothing is uploaded and no credentials are configured while this ADR is Proposed.
