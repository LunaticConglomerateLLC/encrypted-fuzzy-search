# Changelog

Draft for 1.0.0 - not released. The first official release is 1.0.0; earlier v0.x-v4.x numbers
were internal experiments and are not releases. Format: [Keep a Changelog](https://keepachangelog.com/),
versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Four library modules under group `com.wearelunatic`: `efs-crypto-core`, `efs-language-core`,
  `efs-search-core`, `efs-postgres-adapter`.
- Authenticated field encryption with scoped key derivation for tenants, fields and purposes,
  and key versioning for rotation.
- Exact blind indexes for equality lookup, and application-side decrypt-and-verify fuzzy
  matching with explicit accuracy contracts and completeness metadata.
- PostgreSQL storage adapter for protected tokens (adapter only; the core does not depend on it).
- Unicode normalization and multilingual token forms.
- Experimental, opt-in persistent fuzzy candidate indexes (n-gram 2+3, deletion r=1/r=2) with
  no confidentiality claim and not production-eligible.
- Documentation site (Material for MkDocs) with architecture decision records.

### Security

- No configuration is approved for production in 1.0.0. Persistent fuzzy indexes are
  experimental; n-gram indexing is not a confidentiality mechanism for low-entropy personal
  fields. Ingestion trust is an explicit deployment assumption. See `THREAT_MODEL.md` and
  ADR 0004.

### Known limitations

- The architecture decision and the independent review are not complete; numeric risk limits
  are not approved.
- The Census 2000 surname dictionary used in the evaluation is excluded from decision evidence
  because its licence and provenance are unverified.
