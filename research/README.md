# Research workspace (E1 and E2)

Reproducible correctness (E2) and baseline (E1) experiments for the unvalidated
development baseline. This workspace is a separate Gradle build; it is not part of the
library, its CI gate, or any published artifact.

Datasets are downloaded into `research/data/` and results are written to
`research/results/`; both are git-ignored. See `data/README` for provenance.
Chosen-plaintext and dictionary attack tooling is deliberately not part of this workspace.
