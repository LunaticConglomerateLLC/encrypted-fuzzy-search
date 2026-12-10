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
Single-threaded client; PostgreSQL index builds use `synchronous_commit=off` (build time only).
**The PostgreSQL latencies in the first E1 section and in the in-process comparison table were measured through
unpooled connections and are superseded by the pooled results in "Measurement audit" below.** The 100,000-record given-name run spanned an unattended period of the machine.
Raw results and an index of valid files: `evidence/`. 1,000,000 records are measured only for synthetic full names (see below); the real name lists do not contain that many distinct values.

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

Correction (earlier revision of this file): it stated that no unflagged misses were observed. That statement came
from a counter that was never incremented and is withdrawn. After the fix (`silentMissQueries`, a miss without an
incompleteness signal; `missQueriesNotCapFlagged`, a miss with the cap flag unset), the 100,000-record reruns show:

- EFS n-gram retrieval never claims completeness, so none of its misses is silent. Its misses that the cap does not
  explain are the short-string zero-token cases (0–3 queries per run).
- EFS deletion retrieval claims completeness only while the cap is not hit; every miss coincided with the cap flag.
- Lucene misses are silent. With default `maxExpansions` 50 and k=2, 42 of 200 surname queries and 69 of 200
  given-name queries lost true matches with no signal (recall 0.877 and 0.786). `maxExpansions` 1024 still lost
  3 of 200 given-name queries at k=2.

## E1 addendum: in-process placement and 1,000,000 records

The honest 100,000-record rerun added in-process variants of the same retrieval algorithms (`*-mem`: the shipped
`EncryptedFuzzySearchService` over a heap-resident token repository). Median k=1 latency at 100,000 surnames:

| System | placement | p50 (ms) |
|---|---|---|
| Deletion r=1, tokens in PostgreSQL | persistent | 5–8 |
| Deletion r=1, tokens in heap | in-process | 0.03 |
| Deletion r=2, tokens in PostgreSQL | persistent | 11–15 |
| Deletion r=2, tokens in heap | in-process | 0.25–0.56 |
| N-gram 2+3, tokens in PostgreSQL | persistent | 39–59 |
| N-gram 2+3, tokens in heap | in-process | 5–9 |

**Superseded.** The persistent rows in this table include a new TCP connection for every call (see "Measurement
audit"). Retrieval recall and the completeness flags are identical between placements; for latency use the pooled
table below.

One million records. The real lists hold 162,253 distinct surnames and about 100,000 distinct given names, so the
1,000,000-record run uses synthetic full names ("given surname", drawn independently with observed
frequency weights, 1,000,000 distinct values). Independence is an explicit simplification. Seed 20261019,
100 queries per k, in-process systems only; 24 GB heap; same machine as above. Persistent n-gram and deletion r=2
builds were not run at this scale (persistent deletion r=1 was run afterwards, see "Measurement audit").

| System | what the query path touches | p50 / p95 (ms), k=1 | k=1 / k=2 recall | 12-thread throughput (q/s, k=1) | build | retained heap after build |
|---|---|---|---|---|---|---|
| Decrypt-and-scan, 12 threads | ciphertext per query | 258 / 359 | 1.000 / 1.000 | 3.0 | 1.7 s | 98 MB (45 MB ciphertext) |
| Decrypt-and-scan, 1 thread | ciphertext per query | 1,561 / 1,760 | 1.000 / 1.000 | 3.8 | 1.6 s | 97 MB |
| Lucene fuzzy, maxExpansions 50 | plaintext heap index | 3.7 / 4.8 | 1.000 / 1.000 | 1,428 | 1.2 s | 15 MB |
| Lucene fuzzy, maxExpansions 1024 | plaintext heap index | 3.7 / 4.8 | 1.000 / 1.000 | 1,372 | 0.9 s | 14 MB |
| Deletion r=1, EFS tokens in heap | keyed tokens + ciphertext | 0.13 / 0.51 | 1.000 / n/a | 158,835 | 22 s | 3,412 MB |
| N-gram 2+3, EFS tokens in heap, cap 100 | keyed tokens + ciphertext | 239 / 342 | 1.000 / 0.964 | 18.8 | 21 s | 3,940 MB |
| N-gram 2+3, cap 1000 | same index | 257 / 371 | 1.000 / 0.980 | not measured | same | same |

Scaling of p50 (k=1) from 100,000 to 1,000,000 synthetic full names: decrypt-and-scan (12 threads) 22 to 258 ms,
Lucene 0.8 to 3.7 ms, deletion r=1 0.05 to 0.13 ms, n-gram cap 100 18 to 239 ms.

Update cost (200 inserts then 200 removals, one at a time, 1,000,000-record index): Lucene insert p50 0.54 ms
(p95 2.5 ms, includes near-real-time reader refresh), remove 0.14 ms; EFS deletion tokens insert 0.06 ms,
remove 0.02 ms; EFS n-gram insert 0.02 ms, remove 7.6 ms (p95 10 ms; the harness repository removes from posting
lists linearly, so this is a harness cost, not a library measurement); decrypt-and-scan insert 0.003 ms.

Reading these numbers:

- All 1,000,000-record numbers above are warm, in-process, with the ciphertext or the index already in the heap.
  Only the decrypt-and-scan rows are ciphertext-to-result. The scan costs 258 ms at 12 threads and nothing at rest.
- The n-gram index at 1,000,000 records is no faster than the decrypt scan (239 ms versus 258 ms) because overlap
  ranking still touches nearly every record; the cap bounds the result, not the work.
- Lucene confirms an in-process index can answer in single-digit milliseconds, but it holds plaintext terms in the
  heap and offers no protection at rest or in memory. Its completeness limits (silent loss at low
  `maxExpansions`, terms of length 1–2) are documented above.
- Deletion r=1 is fast and complete at 1,000,000 full names, but its heap index is 3.4 GB (about 3.4 KB per
  record) in this unoptimized representation, and its leakage has not been evaluated (E3/E4 not started).
- Full names are long, so the n-gram failure modes found for short surnames (zero shared tokens, small
  count-filter domain) mostly disappear: at 100,000 full names the count-filter variant had recall 1.000 at k=1
  with about 6 candidates on average. The result does not transfer to short single-token fields.

## Measurement audit: pooled PostgreSQL results (supersede the unpooled PostgreSQL numbers)

`PostgresTokenIndexRepository` obtains a connection from the supplied `DataSource` on every call. The first harness
passed a non-pooling `PGSimpleDataSource`, so each query and each insert opened a new TCP connection through the
Docker port forward. On a 20,000-record deletion r=1 index the k=1 median was 6.7 ms unpooled and 1.0 ms pooled
(HikariCP), and the build took 183 s against 42 s (`evidence/E1-surnames-20000-1796905466933.json`, unpooled;
`...1796905280252.json`, pooled). All earlier persistent latencies (5–59 ms at 100,000 records) are therefore
dominated by connection setup and are not representative of a pooled production client. Also, the first PostgreSQL
container ran with the default `shared_buffers` of 128 MB against 400 MB to 1.2 GB indexes.

Rerun: HikariCP pool of 16, a research PostgreSQL 18 container (`compose.research.yaml`: same digest-pinned image,
`shared_buffers=2GB`, `effective_cache_size=5GB`), Docker VM 12 CPUs / 8.2 GB, JVM `-Xmx12g`, seed 20261019, 100
(full names) or 200 queries per group, 12 client threads for throughput, 200 updates. Recall and completeness
counters are unchanged by pooling. Evidence: `evidence/E1-{surnames,given,fullnames}-100000-*.json`,
`evidence/run-e1-pg-pooled-100k.log`, `evidence/E1-fullnames-1000000-1796909408289.json`, `evidence/run-e1-pg-1m.log`.

100,000 distinct surnames, persistent PostgreSQL, k=1 unless noted:

| System | p50 / p95 / p99 (ms) | recall k=1 / k=2 | q/s (12 clients) | build | table + index size | insert / remove p50 (ms) |
|---|---|---|---|---|---|---|
| N-gram 2+3, cap 100 | 46 / 130 / 146 | 0.823 / 0.612 | 137 | 168 s | 401 MB | 1.7 / 0.29 |
| N-gram 2+3, cap 1000 | 64 / 143 / 155 | 0.941 / 0.792 | not measured | same index | same | not measured |
| Deletion r=1 | 0.43 / 0.83 / 1.07 | 1.000 / n/a | 15,178 | 176 s | 389 MB | 1.2 / 0.22 |
| Deletion r=2 | 2.0 / 13 / 17 (k=1); 1.9 / 15 / 22 (k=2) | 1.000 / 0.998 | 2,803 | 239 s | 1,185 MB | 4.5 / 0.47 |

Given names (100,000): n-gram cap 100 63 ms, recall 0.819 / 0.502; cap 1000 81 ms, 0.921 / 0.729; deletion r=1 0.43 ms,
1.000; deletion r=2 3.3 ms, 1.000 / 0.971 (20 of 200 k=2 queries hit the 1000-candidate cap, all flagged).
100,000 synthetic full names: n-gram cap 100 76 ms (recall 1.000 / 0.986), 64 q/s; deletion r=1 0.45 ms, 14,358 q/s.

1,000,000 synthetic full names, persistent deletion r=1 (100 queries per group): p50 / p95 / p99 1.16 / 2.11 / 2.66 ms,
recall 1.000, no capped queries, 11,982 q/s with 12 clients, build 2,013 s (34 minutes), 6.5 GB token table and
index plus 0.29 GB ciphertext (7.2 GB total), insert / remove p50 1.5 / 0.25 ms. Persistent n-gram and deletion r=2
were not run at 1,000,000 records.

What the pooled measurements change:

- Persistent deletion r=1 is not slower than the in-heap variant by orders of magnitude. At 100,000 records it is
  0.4 ms against 0.03–0.05 ms in heap; at 1,000,000 it is 1.2 ms against 0.13 ms. Both are far below the decrypt scan
  (258 ms) at 1,000,000. The earlier "placement changes latency by 100–1000x" statement is withdrawn.
- Persistent n-gram stays slow (tens of milliseconds at 100,000, no better than before) and incomplete. The overlap
  ranking cost, not connection setup, dominates; this part of the earlier conclusion stands.
- Storage amplification is large: deletion r=1 needs 7.2 GB at 1,000,000 full names against 45 MB of ciphertext
  (about 7 KB per record); in heap it is 3.4 GB retained.

Comparability notes (what the tables above do and do not measure):

- Memory columns are retained JVM heap after a forced GC. They exclude the PostgreSQL server's memory, its disk
  and the operating-system cache, and for Lucene they exclude the plaintext value list the harness keeps for result
  verification, so the 14–15 MB Lucene figure is a lower bound.
- Datasets differ across placements: the 1,000,000-record in-process runs and the 1,000,000-record persistent run use
  synthetic full names; most 100,000-record persistent runs use real surnames and given names. Use only rows with the
  same dataset and scale for direct comparison.
- Only decrypt-and-scan is measured ciphertext-to-result. Index systems are measured with the index loaded (in heap)
  or resident in a warm database. Rebuilding an in-process index from ciphertext after a restart was not measured
  (the in-process builds took 21–22 s at 1,000,000 records including encryption in this harness).
- Final verification (decrypt and score) is included in all EFS rows; the Lucene row verifies against the harness's
  plaintext list.
- The in-heap n-gram removal figure (7.6 ms) is a harness artefact (linear posting-list removal).
- JVM heap differed between runs (8, 12 and 24 GB); retained-heap figures are unaffected, throughput of the
  scanning systems could be.
- Single machine, warm caches, one run per configuration; no repeat-variance estimate.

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
- D6. The `EncryptedFuzzySearchService` constructor eagerly creates an ICU4J transliteration provider, and
  `language-core` is an `api` dependency of `search-core`. A consumer of exact or n-gram search therefore pulls in
  ICU4J. This conflicts with the goal of an optional multilingual module.
- D7. Lucene baselines can lose matches silently (see the correction above). Any comparison or recommendation that
  uses Lucene must state `maxExpansions` and the transposition setting.

## Reproduce

```
cd research
../gradlew test                       # E2 tests
build/install/efs-research/bin/efs-research e2pop surnames 20261019
./run-e1.sh                           # E1; needs docker compose -f ../compose.test.yaml up -d --wait
# in-process systems and the synthetic full-name datasets (no database needed)
JAVA_OPTS="-Xmx24g" EFS_THROUGHPUT_SECONDS=10 EFS_UPDATE_OPS=200 \
  build/install/efs-research/bin/efs-research e1 fullnames 1000000 20261019 100 \
  decrypt-par,decrypt-1t,lucene-50,lucene-1024,del1-mem,ngram-mem
# pooled persistent runs; needs docker compose -f compose.research.yaml up -d --wait
./run-e1-pg.sh        # 100,000 records, n-gram and deletion
./run-e1-pg-1m.sh     # 1,000,000 synthetic full names, deletion r=1 (about 35 minutes)
```
