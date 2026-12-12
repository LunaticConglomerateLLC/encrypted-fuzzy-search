# ADR 0001: Package namespace and Maven coordinates

Status: Accepted (owner, 2026-12-12: Option A)

## Context

The code uses the Java package prefix `io.github.lunaticconglomeratellc.encryptedfuzzysearch`, while the build metadata inherited from earlier experiments used the Maven group `com.wearelunatic`. Nothing has been published, so both can still change at no cost to users. After the first release the package names are effectively permanent: renaming them breaks every consumer.

Maven Central requires the publisher to prove control of the group's namespace (Sonatype Central Portal documentation, checked 2026-12-12):

- A reversed domain (`com.wearelunatic`) is verified with a DNS TXT record on `wearelunatic.com`.
- `io.github.<name>` is granted automatically only for a personal GitHub account. The documentation does not describe verification of a GitHub organization namespace such as `io.github.lunaticconglomeratellc`; it points to Sonatype support.

## Options

A. Group `com.wearelunatic`, packages `com.wearelunatic.efs.*`. Requires control of the DNS zone. Matches the organization's published domain and docs site. Requires a one-time package rename now.

B. Group `io.github.lunaticconglomeratellc`, packages unchanged. No rename, but verification depends on a Sonatype support exchange and ties the identity to a GitHub organization name that can be renamed.

C. Group `com.wearelunatic`, packages `io.github.lunaticconglomeratellc...` unchanged. Works technically but the group is not a prefix of the package, which confuses consumers and tooling. Not recommended.

## Proposal

Option A, conditional on the owner confirming control of `wearelunatic.com` DNS. Fall back to B if DNS control is not available.

- Group: `com.wearelunatic`.
- Package root: `com.wearelunatic.efs`, with `.crypto`, `.language`, `.search`, `.postgres`.
- Artifact IDs: `efs-crypto-core`, `efs-language-core`, `efs-search-core`, `efs-postgres-adapter`. A prefix keeps IDs unambiguous in dependency trees.
- Only modules accepted for v1.0.0 are published. `research/`, `kotlin-interop/` and any attack tooling are never published.

## Consequences

- One mechanical rename PR before the architecture freeze; best done before other API work lands to avoid conflicts.
- The Central namespace must be verified before the first upload; this needs the owner's account and DNS access.
- Sonatype's publisher-tier policy (effective 2026-10-01) may require a paid tier for artifacts supporting a commercial product. The owner should check this before relying on the free tier.

## Decision

The owner accepted Option A on 2026-12-12 and confirmed ownership of `wearelunatic.com`, whose DNS is managed in Cloudflare. Artifact IDs use the `efs-*` prefix; the final module list follows the approved architecture. Namespace verification through the official Sonatype process remains to be done by the owner's Central Portal account before any publication attempt.
