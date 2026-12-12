# Encrypted Fuzzy Search

Encrypted Fuzzy Search (EFS) is a Java library for applications that store fields as ciphertext and still need to look records up by approximate match. It derives keyed search tokens so a database can return candidate records without holding the plaintext search values. The application decrypts the candidates and verifies and ranks them before returning results.

!!! warning "Unvalidated development baseline"
    EFS is being rebuilt toward its first stable release, 1.0.0. Nothing in this repository is released or approved for production use. The security evaluation and architecture decisions that determine which search strategies will be supported are still in progress. See [Status and limits](status.md).

## What EFS is not

EFS does not offer zero-leakage search. Any index that lets a server find candidates reveals something to whoever can read the index: for example which records share a token, how often tokens occur, and which records a query touches. How much that matters depends on your data and your attacker, and the project has not yet published an evaluated threat model.

## Where things are

- Source and issue tracker: [LunaticConglomerateLLC/encrypted-fuzzy-search](https://github.com/LunaticConglomerateLLC/encrypted-fuzzy-search).
- Maven coordinates (not yet published): group `com.wearelunatic`, artifact IDs `efs-*`, Java packages under `com.wearelunatic.efs`.
- Design decisions: [architecture decision records](adr/README.md).
