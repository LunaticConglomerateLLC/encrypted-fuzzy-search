# Security boundaries

EFS keeps field values encrypted in the database and uses keyed tokens to find candidate records. Those tokens still reveal patterns about values and searches. EFS is a searchable index with defined leakage; it does not provide zero-leakage or hide which records an application accesses.

## What a database observer can learn

Someone who can inspect the database or observe its queries may learn:

| Index strategy | Possible leakage |
| --- | --- |
| Exact keyed tokens | Equality of repeated normalized values within the same key, tenant, and field scope; token frequency and posting-list sizes. |
| Bigram/trigram tokens | Token equality and frequency, which grams occur together, overlap patterns, and posting-list sizes. |
| Any strategy | Record counts and identifiers, tenant/field partitions, key and transform versions, token volume, and query, access, timing, or result-size patterns visible to that observer. |

Fuzzy search creates several related tokens for each value. An observer may combine their equality and overlap patterns with outside knowledge to infer likely values. Keyed tokens are not ciphertext: they still reveal repeated patterns within their scope.

## What EFS protects—and what it cannot

Field values are encrypted with authenticated encryption. Search tokens are generated with keys kept by the application, so a database alone does not receive the root keys or plaintext search values. The application still handles plaintext while indexing and while decrypting and checking candidates.

This means EFS does not protect data from:

- A compromised application process that can access plaintext or active keys.
- An authorized caller who can issue repeated or carefully chosen searches and observe results, errors, or timing.
- A person who can combine token and access patterns with auxiliary information about the data.
- Old database copies, replicas, or backups that retain ciphertext and token patterns after an update or rotation.

TLS protects data in transit between configured endpoints. It does not hide request sizes, timing, or behavior from those endpoints. EFS does not provide forward or backward privacy, access-pattern hiding, padding, oblivious RAM, or secure deletion from every copy. It is not a security certification.

## Leakage by optional strategy

The default production policy enables exact and bigram/trigram strategies. Other strategies have distinct leakage and accuracy behavior and are not part of the recommended production configuration.

| Optional strategy | Additional concern |
| --- | --- |
| Deletion-neighborhood | Original and deleted-character variants share tokens and create larger, correlated candidate sets. Expansion can grow quickly with value length and edit distance. |
| Soundex | Different names can intentionally map to the same phonetic code, revealing code frequency and collisions. |
| Prefix | Shared prefixes intentionally map to the same tokens; token sets can reveal information about value length. |
| Multilingual transforms | Original, transliterated, tone-folded, or compact forms can co-occur. A transform may merge distinct inputs; it is not language detection or translation. |
| Aliases | Alias terms can add query-time correlations and false positives. Alias text is not a separate stored index, but requests remain sensitive. |

Treat optional strategies as experimental. Review their leakage, false-positive behavior, recall, and storage cost against the application’s data before enabling them. A high final precision does not compensate for candidates that were missed before verification.

## Responsibilities of the application

- Authenticate and authorize each caller before reading or searching a tenant and field.
- Keep root keys in a managed key service and limit which processes and operators can use them.
- Use stable, unambiguous tenant, field, and record identifiers in the encryption context.
- Protect PostgreSQL, backups, replicas, logs, traces, metrics, and telemetry as sensitive stores.
- Keep plaintext, queries, normalized forms, transliterations, raw grams, tokens, and keys out of logs.
- Plan key rotation, reindexing, retention, backup recovery, and key retirement.
- Bound and rate-limit query access, minimize returned data, and avoid detailed errors that reveal match behavior.

The library scopes keys and database records; it does not authenticate callers, enforce application roles, manage key custody, coordinate rotation, or secure a host deployment. Review [key rotation](../guides/key-rotation.md), [PostgreSQL integration](../guides/postgresql.md), and [current limits](../reference/limits.md) as part of an application threat assessment.

For background on searchable-encryption leakage and inference, see [Cash, Grubbs, Perry, and Ristenpart, “Leakage-Abuse Attacks Against Searchable Encryption”](https://eprint.iacr.org/2016/718) and [Oya and Kerschbaum, “Hiding the Access Pattern is Not Enough”](https://www.usenix.org/conference/usenixsecurity21/presentation/oya).
