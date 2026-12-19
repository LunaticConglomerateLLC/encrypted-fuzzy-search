# Threat model

This document states what EFS protects, which attackers the evaluation covers, and what the
evidence does and does not show. It is a findings document, not a security approval: no
configuration is production-approved, and no numeric risk limit has been agreed.

## Assets

- Field plaintext and its encryption key material.
- Tenant and field isolation (derived keys are scoped per tenant, field and purpose).
- The protected index and its index key.

## Attacker capabilities considered

| Model | Attacker can | Covered by |
| --- | --- | --- |
| M1 database observer | read the stored index and ciphertext (dump/snapshot), hold no keys | F1, F2, B1 |
| Dictionary attacker | also hold a list of plausible values | F2, F3, F4 |
| Known plaintext | know some indexed records | F3 |
| Chosen insertion / observation | insert records and see their tokens | F4 (names), F4-A1 (arbitrary strings) |
| Query observer | see query tokens and touched records | F5 |
| Index-key compromise | hold the index key but not the ciphertext key | M6 |
| Cross-tenant observer | read two tenants' indexes | cross-tenant checks |

Out of scope for this evaluation: network and application-layer attackers, ciphertext-key
compromise, side channels in the runtime, and active modification of stored data.

## Trust assumptions

- Ingestion is trusted. If an untrusted party can insert records and observe their tokens,
  insertion decoding applies to every algorithm, including the exact index (see below).
  Ingestion trust is an explicit deployment assumption and configuration, not a guarantee.
- The index key is as sensitive as the ciphertext key for values reachable from a public
  dictionary, and must be protected and rotated on suspected compromise.
- Cryptographic primitives are the JCA ones; EFS does not implement its own ciphers.

## Evidence (E3/E4 evaluation, findings only)

The evaluation uses 10,000 records per field from public name lists (Census surnames and
Social Security given names), five seeds, four algorithms (exact blind index as control,
n-gram 2+3, deletion r=1, deletion r=2) and three dictionaries. Rates below are top-1 exact
recovery for in-dictionary records.

- **Dictionary matching** (issue #2, summary): n-gram 0.68-0.79, deletion r=1 0.05-0.15,
  exact control 0.00-0.10, frequency baseline 0.01-0.10 (surnames/given names/full names).
- **Insertion decoding** was the strongest attack for every algorithm: 10,000 inserted names
  recovered n-gram 1.000, deletion r=1 0.74-0.90 and the exact control 0.65-0.83. 10,000
  arbitrary a-z strings (no name list) recovered n-gram 1.000 as well.
- **Out of dictionary:** no exact recovery by the tested attacks, but partial string leakage
  was observed where measured (character accuracy up to about 0.77). This is not a guarantee.
- **Index-key-only ceiling (M6):** with the index key, equality matching identifies every
  in-dictionary record (1.000, no ambiguity). This is a key-compromise test, not a blind dump.
- **Cross-tenant:** with different tenant keys, no token overlap was found, but n-gram classes
  were almost perfectly linkable across tenants by posting-frequency signatures (about 1.000
  unique and correct), because posting frequencies do not depend on the key.
- **Query linking:** identical queries always link; n-gram tokens also over-link distinct
  queries, and voting recovered in-dictionary query values above the frequency baseline.

The strongest supported claim is **"not falsified under named attacks in this evaluation"**.
A failed attack does not prove security, and a successful attack is evidence that needs
architectural review.

## What EFS does not claim

- No zero-leakage search and no leakage-free configuration.
- No production security claim for persistent fuzzy indexes (n-gram, deletion) or for any
  configuration until the architecture decision (issue #9) and independent review (issue #8)
  are complete and the owner approves.
- No guarantee that a value cannot be recovered because an attack failed.

## Evidence index

The detailed reports are comments on the public issue
[#2](https://github.com/LunaticConglomerateLLC/encrypted-fuzzy-search/issues/2), including the
negative controls, the full per-metric tables and the addenda for insertion, query linking,
index-key ceiling and cross-tenant checks. Raw attack output is kept in a private workspace and
is not published.

The Census 2000 surname list (D3) is excluded from decision evidence because its licence and
provenance are unverified; the runs are kept privately for audit and are not cited as support.
