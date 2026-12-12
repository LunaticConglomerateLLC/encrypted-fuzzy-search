# ADR 0003: Build, release and publishing model

Status: Proposed (needs owner approval)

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
