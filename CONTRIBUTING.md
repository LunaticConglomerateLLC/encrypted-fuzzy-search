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

After Release Please creates a `v*` tag, the library release workflow signs, uploads, validates, and publishes the five library modules to Maven Central. Approval of the `maven-central-staging` GitHub Environment authorizes public publication, not just staging. The workflow checks that the tag points to a commit on `main` and matches the Gradle version before uploading.

The repository targets the `com.wearelunatic` namespace. Before publishing, confirm that this namespace is verified in Central Portal and that the publishing token's account has access to it. Configure a `maven-central-staging` GitHub Environment and store these values there as Actions secrets: `MAVEN_CENTRAL_USERNAME`, `MAVEN_CENTRAL_PASSWORD`, `SIGNING_IN_MEMORY_KEY`, `SIGNING_IN_MEMORY_KEY_ID`, and `SIGNING_IN_MEMORY_KEY_PASSWORD`. The signing key's public half must be available on a public key server. Keep the Central token and private signing key out of the repository, build files, and logs. Require environment reviewers before the release job receives these secrets. Repository- or organization-scoped credentials may also be available to other eligible workflows without that environment's approval.

The workflow retains a user-managed upload so it can check Central's `VALIDATED` response before requesting publication. It requires the deployment ID and package URLs to match exactly the five `com.wearelunatic` artifacts at the release version; missing or extra packages stop the job. It then requests publication, waits for `PUBLISHED`, and runs the POM-only consumer against public Maven Central. No manual Central Portal Publish click is required. Maven Central versions are immutable: confirm the release version and reviewed sources before approving the GitHub deployment. The JMH benchmark module is not published.

Before staging, CI publishes into a fresh local repository and checks all five modules using Maven POM metadata, with Gradle metadata redirection disabled. The separate consumer starts the adapter and Spring integration and exercises cryptographic and language-provider dependencies. It also verifies that removing required POM dependencies makes resolution checks fail. To repeat that unsigned check locally, replace `VERSION` with the current Gradle version:

```sh
repository="$(mktemp -d)"
./gradlew --no-daemon publishToMavenLocal -Dmaven.repo.local="$repository"
python3 scripts/verify_maven_publications.py --repository "$repository" --version VERSION
python3 -m scripts.check_maven_consumer --repository "$repository" --version VERSION
```

This does not verify release signatures, Central Portal validation, or public availability. After publication, run `./gradlew --no-daemon -p examples/maven-consumer clean run -PefsVersion=X.Y.Z` without `efsRepository` to repeat the workflow's public Maven Central consumer check.

The status waiter retries temporary network errors and HTTP 429, 500, 502, 503, and 504 responses within a shared one-hour validation/publication deadline. Authentication and other permanent HTTP errors stop immediately. A failed publication request is not automatically retried: the server may have accepted it before the connection failed. The job summary records the deployment ID as soon as the uploader reports it, before validation. If upload, publication, or the public consumer check is interrupted, inspect Central Portal first: a failed job does not mean that nothing was uploaded or published. Confirm the deployment ID, release tag, and coordinates, then resume without rebuilding or uploading:

```sh
gh workflow run stage-library.yml --ref vX.Y.Z --field deployment_id=DEPLOYMENT-ID
```

Replace both placeholders with the original tag and its deployment ID. Resume retains the protected environment and tag/version checks and needs only the Central credentials, not the signing key. It publishes a matching `VALIDATED` deployment, waits for an existing `PUBLISHING` deployment, or accepts a matching `PUBLISHED` deployment without another publication request. It then repeats the public consumer check, which can also be retried this way if repository availability lags publication. If no ID was captured, find the deployment in Portal before retrying. Leave the input empty only for a deliberate new upload after resolving or removing the previous deployment; do not blindly rerun a failed job. A published version cannot be removed and replaced by this workflow.

Release Please dispatches documentation and library publication in independent jobs for the same newly created tag. A dispatch failure is reported on its own job and does not suppress the other dispatch. Check the downstream workflow runs before recovering; a successful dispatch only means the run was queued. If neither a library release run nor a Central deployment exists, enqueue publication with `gh workflow run stage-library.yml --ref vX.Y.Z`. Recover a missing documentation dispatch with `gh workflow run docs.yml --ref vX.Y.Z`. Use the existing tag rather than recreating the release. If a Central deployment already exists, use the resume command above instead of uploading again.

CI runs `./gradlew clean check` on JDK 21 and 25. `check` includes formatting, compiler static warnings, tests, and a per-module 90% JaCoCo line-coverage gate for modules with production sources. Coverage reports are generated under each module's `build/reports/jacoco/test/` directory. New or updated dependencies are reviewed for vulnerabilities and allowed licenses; the scheduled dependency audit also generates a CycloneDX SBOM.

### Release process

Google release-please reads Conventional Commits on `main` and opens a release pull request that updates the changelog, manifest, and root Gradle version. Review and merge that pull request to publish the `vX.Y.Z` tag and GitHub release. The workflow uses GitHub Actions' built-in `GITHUB_TOKEN` (available as `github.token`), so no separately configured token secret is required. Because events created with this token do not normally trigger other workflows, checks on the release pull request may need manual approval and downstream workflows will not run automatically. If unattended CI on release pull requests is required, configure a GitHub App token or personal access token with the required repository permissions and use it instead. Release failures are reported by Actions and require fixing the workflow/configuration before retrying.

## Documentation site

Pull requests build the MkDocs site in strict mode and test its deployment configuration. Performance-relevant changes require a comparison for the current PR head. Add the `run-performance` label after the change is ready to measure; this starts the roughly 30-minute comparison. The job uses the `benchmark-review` GitHub Environment, which must be configured with required reviewers in repository settings. The `Performance benchmark policy` check should be marked required in the repository ruleset or branch protection after the policy workflow lands on the default branch. Docs-only changes pass that check without a benchmark. If another commit is pushed after a successful run, remove and reapply the label to measure the new head. PR jobs do not receive Cloudflare credentials. The documentation site is deployed only for `v*` release tags. Release Please dispatches the documentation workflow for the tag it creates, because its built-in `GITHUB_TOKEN` does not start a workflow from the tag push. The deploy uses the newest performance-relevant merged PR included in the release. If that PR has no successful, unexpired artifact for its exact head, publication stops instead of using older measurements. It does not rerun benchmarks. Artifacts are configured to be retained for up to 90 days, subject to the repository's retention policy. To manually republish, run the workflow with GitHub CLI or the Actions API and select a release tag as the ref. The tag must point to a commit on `main`.

Before the first deployment, a Cloudflare owner must confirm that `wearelunatic.com` is an active zone with proxied DNS, create the `encrypted-fuzzy-search-docs` Worker, and attach the two routes in `wrangler.jsonc`. Those routes cover only `/encrypted-fuzzy-search` and its descendants; the organization website repository continues to own `/` and the rest of the hostname. Creating a Worker requires Workers product Admin access. For routine deployment, use an API token with Editor access to this Worker; if a deployment needs to add or change routes, also grant Workers Routes Write for only the `wearelunatic.com` zone. The `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` values are configured as organization Actions secrets and must be available to this repository. Never put either value in the repository or print it in logs. Pull-request jobs do not receive these secrets. If deployment fails during a cutover, remove only these two routes to restore the existing site behavior for this path.

The policy runs code checked out from the PR base, not the proposed head. A repair to that code must first land through maintainer review before rerunning the policy against it; changing the candidate alone cannot repair a broken base entrypoint. Run the helpers from the repository root as modules (`python3 -m scripts.check_pr_performance_policy` and `python3 -m scripts.publish_release_benchmarks --help`), without setting `PYTHONPATH`. After repairing a documentation dispatch or deployment failure, use `gh workflow run docs.yml --ref vX.Y.Z` for the intended existing release tag. This retries publication of the existing benchmark artifact, not the benchmark itself.

The Worker serves the generated `site/` directory under `/encrypted-fuzzy-search/`; it does not upload a second copy nested under that path. Wrangler's `assets.base_path` requires version 4.148.0 or later. See [Cloudflare's subdirectory guide](https://developers.cloudflare.com/workers/static-assets/routing/advanced/serving-a-subdirectory/) and [Workers route permissions](https://developers.cloudflare.com/workers/authorization/workers/) for the current platform details.

To preview the built files locally without deploying them, run `python3 -m mkdocs build --strict` and then `npx --yes wrangler@4.148.0 dev --local --config wrangler.jsonc`. Performance comparisons are produced during pull request validation and are not rerun during documentation publication. The release page identifies the baseline, candidate, and release revisions.

After the Cloudflare routes and published site have been verified, disable the repository's previous GitHub Pages publishing source if it is still enabled. The documentation workflow no longer uploads a Pages artifact.

## Dependencies

Read [DEPENDENCIES.md](DEPENDENCIES.md) before adding a dependency. New direct and transitive dependencies must be open source, pass the project license policy, and be reviewed for security and maintenance risk.
