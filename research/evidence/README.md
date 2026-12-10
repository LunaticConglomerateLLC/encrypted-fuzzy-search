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

PostgreSQL systems (`ngram-pg`, `del1-pg`, `del2-pg`) were run at 10,000 and 100,000 records on the first pass only
(files without `silentMissQueries`). They were not rerun after the counter fix, and were not run at 1,000,000
records (index build takes about three hours per index at that scale).
