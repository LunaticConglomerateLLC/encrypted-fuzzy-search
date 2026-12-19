# Status and limits

This page describes what is known today. It will be replaced by the full supported-configuration reference when the 1.0.0 architecture is approved.

## Modules

| Module | Responsibility |
| --- | --- |
| `efs-crypto-core` | Authenticated field encryption, key derivation and blind-index primitives |
| `efs-language-core` | Text normalization, script handling and language variants |
| `efs-search-core` | Search API, strategies, candidate planning, scoring and leakage policy |
| `efs-postgres-adapter` | PostgreSQL storage for protected tokens |

None of these is published to Maven Central yet.

## Supported and experimental

The supported v1 path is authenticated field encryption, exact blind indexes, and fuzzy
matching by decrypting and verifying candidates in the application.

| Approach | Status |
| --- | --- |
| Persistent n-gram index (2+3) | Experimental, opt-in. Not default, not supported, no confidentiality claim, not production-eligible |
| Persistent deletion-variant index (r=1, r=2) | Experimental, opt-in. Deletion r=1 is a candidate only: insertion-vulnerable, leakage not characterized |
| Exact blind index | Supported for equality lookup |
| Decrypt-and-verify in the application | Supported fuzzy path |

## What the evaluation showed

Measurements come from public name lists at 10,000 records per field, five seeds, on one
machine. They are findings, not a verdict, and the strongest supported wording is "not
falsified under named attacks in this evaluation".

- Dictionary matching recovered in-dictionary values for every algorithm (top-1: n-gram
  0.68-0.79, deletion r=1 0.05-0.15, exact control 0.00-0.10).
- Chosen-plaintext insertion decoding was the strongest attack for every algorithm,
  including the exact control (0.65-1.000). Ingestion trust is therefore an explicit
  deployment assumption.
- Out-of-dictionary values had no exact recovery by the tested attacks, but partial string
  leakage was observed. This is not a guarantee.
- Index-key compromise identifies every in-dictionary record. Cross-tenant indexes with
  different keys had no token overlap, yet n-gram records were linkable by posting-frequency
  signatures.

See the repository's THREAT_MODEL.md and the reports on the public issue tracker for the
full tables and caveats.

## Completeness

A search result is only complete relative to an explicit domain, and only if the candidate limit was not hit. Results report when a limit truncated the candidate set. Do not rely on a result being complete unless the response says so.

## Leakage

An index stored in a database can reveal equality between values, token frequencies, overlap between records, candidate sets for a query, and access patterns. The attack evaluation has been run, but no configuration is approved as secure for production: the architecture decision and the independent review are not complete. No configuration is leakage-free.

The Census 2000 surname dictionary is excluded from decision evidence because its licence and provenance are unverified.
