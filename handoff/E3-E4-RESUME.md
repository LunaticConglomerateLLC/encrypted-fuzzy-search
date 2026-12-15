# Handoff: resume EFS security validation (E3/E4) and v1.0.0 preparation

Written 2026-12-15 by the agent session that did the work below. This file is a recap for the
next agent or person. It is not a release note and is not part of the published documentation.

## Last instructions from the owner (verbatim)

> can you review and resume this work?

> ok without breaking any cybersecurity risk, is it possible for you to open a branch, add into
> that any temporary work you have done so far, the last prompt I provided to you and a recap so
> that I would ask another agent to pick this app later?

> reboot the current session, trying to complete everything previously not possible

## Where things are

- Repository: `LunaticConglomerateLLC/encrypted-fuzzy-search` (public). This branch is
  `handoff/e3e4-validation`, based on `origin/main` at `fd11cf7`.
- Issues, milestones and the project board are the system of record on GitHub
  (Project "EFS v1.0.0", milestone `v1.0.0`, milestone `Validation programme (P0, E1-E4)`).
- `research/` in this repository holds the E1/E2 harness and recorded evidence
  (`research/FINDINGS-E1-E2.md`, `research/evidence/`).
- The E3/E4 attack tooling is **not in this repository** by design, and it is **not on this
  machine**. It lived in the private workspace `/Users/scislagh/_STEFANO/efs-private/e3e4/` on the
  previous machine. Recover it from there (or the owner's backup) before continuing.

## Current state of the project

EFS is a Java 21 multi-module library (`crypto-core`, `language-core`, `search-core`,
`postgres-adapter`) under Maven group `com.wearelunatic`, packages `com.wearelunatic.efs`,
artifact IDs `efs-*`. It is an **unvalidated development baseline**: no production configuration
is approved. The first official release will be v1.0.0 and needs explicit owner approval.

Merged on `main`: the imported modules, the E1/E2 research workspace, the Kotlin interop check,
the documentation site skeleton (Material for MkDocs, Cloudflare Workers via the existing
`wrangler.jsonc`), rebuilt `AGENTS.md`, CI with pinned actions plus Kotlin/research jobs, and ADRs
0001–0003 (namespace accepted; docs hosting accepted conditionally; release model proposed).

Measured so far (details in `research/FINDINGS-E1-E2.md`):
- Persistent n-gram indexing is not a credible default: cap saturation, incomplete recall, and no
  speed advantage over a parallel decrypt scan at 100K–1M records.
- Persistent deletion r=1 is fast (0.4 ms at 100K, 1.2 ms at 1M pooled PostgreSQL) and complete
  within its bounds while the cap is not hit, but it stores about 7 KB per record and its leakage
  has not been evaluated.
- In-process search and decrypt-scan remain viable; Lucene is a performance reference only.
- Short strings can share no n-gram token at edit distance 1 (for example `lee` / `lxe`).

## The validation programme (P0, E3, E4)

The owner approved the **direction** of the P0 v3 methodology and authorized held-out E3/E4 runs
once the preregistration manifest is frozen and verified against the complete document. Numeric
risk-acceptance limits remain **unapproved**; results must be reported as findings, never as
pass/fail security approvals. The full P0 v3 text is in the comment on issue #2
(`gh issue view 2 --comments`), and the working copy was `P0-v3-preregistration-DRAFT.md` in the
private workspace.

Before running anything, re-read P0 v3 and surface any assumption not covered by the approval.
Known open assumptions:
- D3 uses the Census 2000 surname list (same country, earlier era); its licence is unverified.
- Full names are synthetic (independent pairing), because real lists have too few distinct values.
- Real lists contain about 162K distinct surnames and about 100K distinct given names, so the
  1M scale cannot be reached for S1 classes; use 10K or 100K for E3/E4.
- Attack effort and tuning budgets are not yet fixed.
- The owner has not set numeric limits or approved a reviewer.

## E3/E4 tooling: what existed

Private Gradle project `e3e4/tooling` (package `efs.attack`, includeBuild substituting
`com.wearelunatic:efs-*`), plus `e3e4/data` (public name lists with checksums in
`e3e4/DATA-MANIFEST.md`) and `e3e4/README.md`. Classes and their roles:

- `Algorithm`: the token strategies under test (exact X, bigram+trigram N23, deletion r=1 D1, r=2 D2).
- `AttackerView`: derives the keyed token set of a value (the view a database observer gets);
  `observedToken` is evaluator-only ground truth.
- `Plain`: plaintext item sets matching each algorithm's token identities (used by the attacker
  as hypotheses, never as keyed output).
- `ObservedIndex`: the snapshot as the observer sees it (distinct token classes, counts, postings).
- `Splits`, `Population`, `Data`, `Universe`: deterministic splits, frequency-weighted record
  draws, public name-list loading, and the field-class/dictionary partitioning (D1/D2/D3, held-out
  out-of-dictionary share).
- `Baselines`: B1 frequency prior (and the analytic B0).
- `Metrics`, `Stats`: top-k rates, expected guesses, paired bootstrap intervals, minimum detectable
  effect, edit distance, character accuracy, bigram recall.
- `FrequencyAlignment` (F1), `SetMatching` (F2/F3: class-to-entry matching with anchors from known
  plaintext), `InsertionAttack` (F4: chosen-plaintext decoding, exact and group-level), `QueryLinking`
  (F5), `Assembly` (path assembly for out-of-dictionary values and deletion-variant reconstruction).
- `Eval` (driver writing CSV rows): **incomplete**. It was being written when the session ended;
  it must be finished and reviewed rather than trusted.
- Tests on toy data only: `ToolingSanityTest`, `SetMatchingTest`, `InsertionAttackTest`,
  `UniverseTest`, with `ToyNames`. They validate the harness, not the algorithm's security.

Toy-data observations (not results, do not quote as evidence): the harness can exploit token
relations; a small known dictionary is almost fully identifiable; the permuted-label negative
control showed no advantage; group-level decoding was needed for F4 to work at all.

## Next steps, in order

1. Recover the private tooling, verify it against this recap, and finish `Eval`.
2. Re-read P0 v3; record the manifest (documents, data checksums, splits, seeds, parameters,
   attack code) and post its SHA-256 on issue #2. Never tune on held-out data.
3. Run the held-out evaluation once, record deviations, and write findings per cell. Report
   absolute recovery, advantage over baselines, rare and out-of-dictionary recovery, partial
   recovery, insertion budgets, intervals, control outcomes.
4. Ask the owner to approve an independent reviewer (#8) before adopting conclusions.
5. Feed the evidence into the architecture decision (#9) and the API review (#38).

## Rules to keep (from `AGENTS.md`)

- Never publish Maven artifacts, deploy production documentation, create tags or releases, or
  change Cloudflare routes/DNS/Workers without the owner's explicit approval.
- Never commit attack tooling, datasets or detailed attack results to the public repository.
- Never describe a configuration as secure because an attack failed.
- Keep self-review labelled as self-review.
