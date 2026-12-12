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

## Search strategies

Measurements so far come from synthetic and public-name datasets on one machine, and they are inputs to a decision rather than a verdict.

| Approach | What the measurements show | Status |
| --- | --- | --- |
| Persistent n-gram index | Slow at the candidate caps tested, and recall dropped when the candidate limit truncated results | Not a credible default; likely to be removed or restricted |
| Persistent deletion-variant index | Low candidate-retrieval latency, but large storage growth, and its leakage has not been evaluated | Under evaluation |
| In-process search | Viable alternative | Under evaluation |
| Decrypt-and-scan | Viable alternative | Under evaluation |

Latency numbers in the project's research notes measure candidate retrieval, not the full path from ciphertext to verified result. Compare them with that in mind.

## Completeness

A search result is only complete relative to an explicit domain, and only if the candidate limit was not hit. Results report when a limit truncated the candidate set. Do not rely on a result being complete unless the response says so.

## Leakage

An index stored in a database can reveal equality between values, token frequencies, overlap between records, candidate sets for a query, and access patterns. EFS has not yet completed its attack evaluation, so no configuration is approved as secure for production.
