# Research workspace (E1 and E2)

Reproducible correctness (E2) and baseline (E1) experiments for the unvalidated
development baseline. This workspace is a separate Gradle build; it is not part of the
library, its CI gate, or any published artifact.

Datasets are downloaded into `research/data/` and results are written to
`research/results/`; both are git-ignored. See `data/README` for provenance.
Chosen-plaintext and dictionary attack tooling is deliberately not part of this workspace.

Optional environment variables for `e1`: `EFS_THROUGHPUT_SECONDS` (concurrent client threads, k=1) and
`EFS_UPDATE_OPS` (timed single-record inserts then removals). Datasets: `surnames`, `given`, `fullnames`.
