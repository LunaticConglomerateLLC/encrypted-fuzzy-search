# Contributing

This project is a reusable Java and Kotlin library. Keep the core independent of application frameworks, and put storage or framework integrations in their own modules.

## Changes

- Include focused tests with every behavior change.
- Maintain at least 90% line coverage per module containing production sources; CI enforces the gate.
- Tests use TestNG. Keep randomized/property-style tests reproducible by using explicit fixed seeds and reporting the seed when a generated case fails.
- Never add plaintext field values, normalized search values, raw grams, protected tokens, or secrets to logs or committed fixtures.
- Document changes to cryptographic formats, normalization behavior, search guarantees, and leakage.
- Keep public APIs compatible across Java and Kotlin callers.

## Commit messages and releases

Use Conventional Commits, for example:

```text
feat(search-core): add bounded candidate retrieval
fix(crypto-core): reject malformed ciphertext headers
docs: clarify index leakage
```

Release-please will use these commits to propose version and changelog updates. Do not edit generated release notes or version files by hand unless the release workflow specifically requires it.

### Maven Central publication

The release workflow stages signed artifacts in the Central Portal after Release Please creates a `v*` tag. A maintainer must review the deployment validation and publish it in the Central Portal; staging does not make the artifacts public. The workflow checks that the tag points to `main` and matches the Gradle version before uploading.

The repository uses the verified `com.wealunatic` namespace. Configure a `maven-central-staging` GitHub Environment and store these values there as Actions secrets: `MAVEN_CENTRAL_USERNAME`, `MAVEN_CENTRAL_PASSWORD`, `SIGNING_IN_MEMORY_KEY`, `SIGNING_IN_MEMORY_KEY_ID`, and `SIGNING_IN_MEMORY_KEY_PASSWORD`. The signing key's public half must be available on a public key server. Keep the Central token and private signing key out of the repository, build files, and logs. Environment reviewers can be required before the release job receives these secrets.

The staging workflow runs with the release tag as its ref. After it succeeds, review the deployment's coordinates, POM metadata, signatures, and validation in the Central Portal before selecting Publish. Maven Central versions are immutable, so confirm the version and artifacts before publishing. The JMH benchmark module is not published.

CI runs `./gradlew clean check` on JDK 21 and 25. `check` includes formatting, compiler static warnings, tests, and a per-module 90% JaCoCo line-coverage gate for modules with production sources. Coverage reports are generated under each module's `build/reports/jacoco/test/` directory. New or updated dependencies are reviewed for vulnerabilities and allowed licenses; the scheduled dependency audit also generates a CycloneDX SBOM.

### Release process

Google release-please reads Conventional Commits on `main` and opens a release pull request that updates the changelog, manifest, and root Gradle version. Review and merge that pull request to publish the `vX.Y.Z` tag and GitHub release. The workflow uses GitHub Actions' built-in `GITHUB_TOKEN` (available as `github.token`), so no separately configured token secret is required. Because events created with this token do not normally trigger other workflows, checks on the release pull request may need manual approval and downstream workflows will not run automatically. If unattended CI on release pull requests is required, configure a GitHub App token or personal access token with the required repository permissions and use it instead. Release failures are reported by Actions and require fixing the workflow/configuration before retrying.

## Documentation site

Pull requests build the MkDocs site in strict mode and test its deployment configuration. Performance-relevant changes require a comparison for the current PR head. Add the `run-performance` label after the change is ready to measure; this starts the roughly 30-minute comparison. The job uses the `benchmark-review` GitHub Environment, which must be configured with required reviewers in repository settings. The `Performance benchmark policy` check should be marked required in the repository ruleset or branch protection after the policy workflow lands on the default branch. Docs-only changes pass that check without a benchmark. If another commit is pushed after a successful run, remove and reapply the label to measure the new head. PR jobs do not receive Cloudflare credentials. The documentation site is deployed only for `v*` release tags. Release Please dispatches the documentation workflow for the tag it creates, because its built-in `GITHUB_TOKEN` does not start a workflow from the tag push. The deploy uses the newest performance-relevant merged PR included in the release. If that PR has no successful, unexpired artifact for its exact head, publication stops instead of using older measurements. It does not rerun benchmarks. Artifacts are configured to be retained for up to 90 days, subject to the repository's retention policy. To manually republish, run the workflow with GitHub CLI or the Actions API and select a release tag as the ref. The tag must point to a commit on `main`.

Before the first deployment, a Cloudflare owner must confirm that `wearelunatic.com` is an active zone with proxied DNS, create the `encrypted-fuzzy-search-docs` Worker, and attach the two routes in `wrangler.jsonc`. Those routes cover only `/encrypted-fuzzy-search` and its descendants; the organization website repository continues to own `/` and the rest of the hostname. Creating a Worker requires Workers product Admin access. For routine deployment, use an API token with Editor access to this Worker; if a deployment needs to add or change routes, also grant Workers Routes Write for only the `wearelunatic.com` zone. The `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` values are configured as organization Actions secrets and must be available to this repository. Never put either value in the repository or print it in logs. Pull-request jobs do not receive these secrets. If deployment fails during a cutover, remove only these two routes to restore the existing site behavior for this path.

The Worker serves the generated `site/` directory under `/encrypted-fuzzy-search/`; it does not upload a second copy nested under that path. Wrangler's `assets.base_path` requires version 4.148.0 or later. See [Cloudflare's subdirectory guide](https://developers.cloudflare.com/workers/static-assets/routing/advanced/serving-a-subdirectory/) and [Workers route permissions](https://developers.cloudflare.com/workers/authorization/workers/) for the current platform details.

To preview the built files locally without deploying them, run `python3 -m mkdocs build --strict` and then `npx --yes wrangler@4.148.0 dev --local --config wrangler.jsonc`. Performance comparisons are produced during pull request validation and are not rerun during documentation publication. The release page identifies the baseline, candidate, and release revisions.

After the Cloudflare routes and published site have been verified, disable the repository's previous GitHub Pages publishing source if it is still enabled. The documentation workflow no longer uploads a Pages artifact.

## Dependencies

Read [DEPENDENCIES.md](DEPENDENCIES.md) before adding a dependency. New direct and transitive dependencies must be open source, pass the project license policy, and be reviewed for security and maintenance risk.
