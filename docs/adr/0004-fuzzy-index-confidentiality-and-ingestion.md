# ADR 0004: Fuzzy index confidentiality boundary and ingestion assumptions

Status: Proposed - not accepted. No numeric risk threshold is approved and no option is
production-eligible. This record documents the evidence; it does not accept a security posture.

## Context

The E3/E4 evaluation measured recovery against public name lists at 10,000 records per field,
five seeds, with an exact blind index as control, n-gram 2+3 and deletion r=1/r=2 indexes, and
several dictionaries. In-dictionary top-1 exact recovery (mean, five seeds):

| Field | Algorithm | Dictionary matching | Insertion decoding (10k names) | Insertion (10k arbitrary strings) |
| --- | --- | --- | --- | --- |
| Surnames | n-gram 2+3 | 0.68 | 1.000 | 1.000 |
| Surnames | deletion r=1 | 0.15 | 0.739 | 0.097 |
| Surnames | exact (control) | 0.10 | 0.651 | 0.013 |
| Given names | n-gram 2+3 | 0.79 | 1.000 | 1.000 |
| Given names | deletion r=1 | 0.05 | 0.901 | 0.141 |
| Given names | exact (control) | 0.01 | 0.829 | 0.013 |
| Full names | n-gram 2+3 | 0.003 | 1.000 | 0.998 |
| Full names | deletion r=1 | 0.003 | 0.307 | 0.000 |
| Full names | exact (control) | 0.00 | 0.270 | 0.000 |

- Out-of-dictionary values had no exact recovery by the tested attacks, but partial leakage
  was observed; this is not a guarantee.
- Insertion decoding affected every algorithm, including the exact control, so it is a
  deployment-wide insertion/observation property, not specific to a strategy.
- With different tenant keys, no token overlap was found, but n-gram classes were almost
  perfectly linkable across tenants by posting frequencies.
- With the index key, equality matching identifies every in-dictionary record.

## Decision (proposed, needs owner approval)

- The supported v1 path is authenticated field encryption, exact blind indexes, and fuzzy
  matching by decrypting and verifying candidates in the application.
- Persistent fuzzy candidate indexes (n-gram 2+3, deletion r=1/r=2) are experimental and
  opt-in: not default, not supported, no confidentiality claim, not production-eligible.
  N-gram indexing is not a confidentiality mechanism for low-entropy personal fields.
- Deletion r=1 remains a candidate only: insertion-vulnerable, leakage profile not
  characterized, storage amplification about 160x at 1M full names.
- Ingestion trust is an explicit deployment assumption and configuration.
- Values from a public dictionary indexed under a compromised index key are exposed; the
  index key must be protected and rotated on suspected compromise.

## Consequences

Fuzzy indexes stay available for evaluation while clearly marked experimental. No option is
production-eligible. Numeric limits, reviewer approval and the architecture decision remain
owner decisions. The Census 2000 surname dictionary is excluded from decision evidence
because its licence and provenance are unverified.
