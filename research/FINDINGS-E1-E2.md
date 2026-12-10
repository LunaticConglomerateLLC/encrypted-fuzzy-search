# E1 and E2 findings (unvalidated development baseline, commit 77bd662)

Scope: retrieval correctness and baseline performance for surnames and given names.
Nothing here is a security result; chosen-plaintext and dictionary attack work is out of scope.

## Environment

Apple M3 Pro (6 performance + 6 efficiency cores), 36 GB RAM, macOS 27.2.1, OpenJDK 25.0.4.1 (Zulu),
Gradle 9.8.1, PostgreSQL 18 (digest-pinned image in `compose.test.yaml`, Docker 27.5.1), Lucene 10.5.2,
PostgreSQL JDBC 42.7.13. Seed 20261019. Records are distinct lower-cased names sampled uniformly from
the 2010 Census surname list (162,253 names) and the aggregated SSA given-name list. Queries: 200 with
one random edit (k=1), 200 with two random edits (k=2), 50 random strings. Ground truth is a brute-force
`levenshtein-codepoint-v1` scan. All systems finish with the same scorer.
Single-threaded client, no pooling; PostgreSQL index builds use `synchronous_commit=off`
(build time only). The 100,000-record given-name run spanned an unattended period of the machine.
Raw results: `evidence/`. 1,000,000 records are not yet measured.

## E1: latency and recall at 100,000 records (surnames; given names are similar)

| System | k=1 recall | k=2 recall | p50 / p95 latency (k=1) | Index footprint |
|---|---|---|---|---|
| Decrypt-and-scan, 1 thread | 1.000 | 1.000 | 117 / 124 ms | 4 MB (ciphertext) |
| Decrypt-and-scan, 12 threads | 1.000 | 1.000 | 19 / 23 ms | 4 MB |
| Plaintext scan in heap (control, no protection) | 1.000 | 1.000 | 14 / 20 ms | n/a |
| Lucene FuzzyQuery, default `maxExpansions` 50 | 1.000 | 0.877 (0.786 given) | 0.6 / 1.3 ms | n/a (plaintext) |
| Lucene FuzzyQuery, `maxExpansions` 1024 | 1.000 | 1.000 (0.998 given) | 0.4 / 0.6 ms | n/a (plaintext) |
| Lucene FuzzyQuery, constant-score rewrite | 1.000 | 1.000 | 0.4 / 0.5 ms | n/a (plaintext) |
| Persistent n-gram (PostgreSQL), cap 100 | 0.823 | 0.612 | 39 / 55 ms | 421 MB |
| Persistent n-gram (PostgreSQL), cap 1000 | 0.941 | 0.792 | 53 / 74 ms | 421 MB |
| Deletion neighbourhood r=1 (PostgreSQL) | 1.000 | n/a | 8 / 13 ms | 408 MB |
| Deletion neighbourhood r=2 (PostgreSQL) | 1.000 | 0.998 (0.971 given) | 11 / 31 ms | 1,243 MB |

At 10,000 records the persistent n-gram index (13–20 ms) was slower than a 12-thread decrypt scan (2 ms).
Lucene numbers are plaintext, in-process, and do not provide confidentiality; they bound what an in-process
placement could achieve if an equivalent protected structure existed.

Observations:

- At 100,000 records a parallel decrypt scan (about 19 ms) is faster than the persistent n-gram index
  (39–59 ms) and complete. The only protected-index configuration faster than the scan with full recall
  at k=1 is deletion neighbourhood r=1, at roughly 100x the storage of the ciphertext.
- Lucene's default `maxExpansions` silently truncates term expansion and loses true matches at k=2.
- Index size grows quickly: 408 MB to 1.2 GB for 100,000 short names.

## E2: retrieval correctness

All seven tests in `E2CorrectnessTest` pass.

1. Count-filter bound (exhaustive over strings of length at most 6 on a 3-letter alphabet, q = 2 and 3,
   k = 1 and 2): if the edit distance is at most k, the strings share at least |G(query)| - k*q distinct grams.
   No violations.
2. The plaintext gram model matches the shipped HMAC tokens exactly (all pairs over a test set).
3. Short strings: `lee` and `lxe` (edit distance 1) share no bigram or trigram token, so n-gram retrieval
   cannot return them at any candidate cap. Across real names, single-edit queries that share no token
   with the stored name: length 2, 59%; length 3, 14%; length 4 and above, 0% (all 1.0M+ queries per bucket checked
   for sampled names; see `evidence/E2-population-*.md`). Stratified over distinct names: 0.2%.
4. Deletion neighbourhood radius 1 and 2: every pair within the radius shares a token (exhaustive).
5. The service never claims completeness for n-gram retrieval (`candidateRetrievalComplete()` is false,
   bounded-fuzzy requests are rejected without a deletion strategy), and deletion retrieval states completeness
   when the cap is not hit.
6. The candidate limit is a rank limit: true matches ranked below the limit are dropped and the outcome reports
   `candidateLimitExceeded`.

Across every EFS run, each query that missed a true match also had the cap or no-guarantee flag set; no
unflagged misses were observed (`finalMissQueriesNotFlagged` = 0 in the evidence files).

### Defects and design findings

- D1. The n-gram candidate query ranks by shared-token count and applies only a limit; it has no minimum-overlap
  threshold. For realistic data the shared bigram alphabet makes most records candidates, the cap saturates
  (about 100% of k=1 queries at 100,000 records), and true matches are cut. Recall at 100,000 records is 0.82–0.94
  (k=1) and 0.50–0.79 (k=2) depending on the cap.
- D2. A research variant that applies the count-filter threshold T = |G(query)| - k*q (bigrams only, in-memory)
  returns only candidates that satisfy the proven bound and reports "no guarantee" when T < 1. It removes
  silent loss inside its domain (zero unflagged misses) but the domain is narrow for names: k=1 needs length
  4 or more, k=2 needs length 6 or more, so 7–9% (k=1) and 31–38% (k=2) of queries fall outside it at 100,000
  records. It does not make n-gram retrieval a complete bounded-fuzzy strategy for short names.
- D3. Deletion neighbourhood is complete only while the candidate cap is not hit. At 100,000 records with r=2,
  short queries produce more than 1,000 candidates (8–31 of 200 k=1 queries, 2–20 of 200 k=2 queries), recall
  falls to 0.971–0.998, and each miss is flagged. Raising the cap is bounded by `MAX_CANDIDATE_LIMIT` = 1000.
- D4. The canonical normalizer is Unicode NFC only. It does not case-fold, so `Smith` and `smith` are different
  index values unless the application folds case first. This workspace folds case before indexing.
- D5. `EncryptedFuzzySearchService` and `TokenIndexRepository` expose `java.sql.SQLException` and token types,
  so the placement abstraction does not yet exist (architecture finding, not a correctness defect).

## Reproduce

```
cd research
../gradlew test                       # E2 tests
build/install/efs-research/bin/efs-research e2pop surnames 20261019
./run-e1.sh                           # E1; needs docker compose -f ../compose.test.yaml up -d --wait
```
