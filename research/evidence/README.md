# Evidence index

Result files are named `E1-<dataset>-<records>-<epoch-millis>.json`. Environment, seed and git commit are inside each file.

## Validity of the unflagged-miss counter

Files written before the counter fix do not contain a `silentMissQueries` field. In those files
`finalMissQueriesNotFlagged` is always 0 because the counter was never incremented. Their recall, candidate,
latency, build-time and footprint numbers are valid; the unflagged-miss claim must not be taken from them.
Files that contain `silentMissQueries` and `missQueriesNotCapFlagged` have the corrected counters:

- `E1-surnames-100000-1796898864344.json`, `E1-given-100000-1796898900846.json` (in-process systems, honest rerun, log `run-e1-honest-100k.log`)
- `E1-fullnames-{10000,100000,1000000}-*.json` and `E1-fullnames-20000-*.json` (smoke run)

Counters:

- `silentMissQueries`: a true match was missed and the system gave no incompleteness signal.
- `missQueriesNotCapFlagged`: a true match was missed and the cap/no-guarantee flag was not set. For n-gram
  retrieval this is not a silent miss (that strategy never claims completeness), but it shows misses that the
  cap does not explain, for example short strings with no shared token.

## Persistent (PostgreSQL) runs

The first PostgreSQL pass (10,000 and 100,000 records, files without `silentMissQueries`) used unpooled connections.
Its recall and footprint numbers are valid; its latency, throughput and build-time numbers are not representative
(see "Measurement audit" in `../FINDINGS-E1-E2.md`).

Pooled reruns (HikariCP, tuned PostgreSQL container, corrected counters):

- `E1-surnames-100000-1796906156924.json`, `E1-given-100000-1796906864883.json`, `E1-fullnames-100000-1796907344436.json`, log `run-e1-pg-pooled-100k.log`
- `E1-fullnames-1000000-1796909408289.json` (persistent deletion r=1 only), log `run-e1-pg-1m.log`
- `E1-surnames-20000-1796905280252.json` (pooled) and `E1-surnames-20000-1796905466933.json` (unpooled): the pairing that exposed the connection-setup cost
