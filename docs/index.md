# Encrypted Fuzzy Search

Encrypted Fuzzy Search (EFS) is a Java library for applications that store fields as ciphertext and still need to look records up by approximate match. It derives keyed search tokens so a database can return candidate records without holding the plaintext search values. The application decrypts the candidates and verifies and ranks them before returning results.

!!! warning "Preparing 1.0.0"
    The supported v1 path is authenticated field encryption, exact blind indexes, and fuzzy matching by decrypting and verifying candidates in the application. Persistent fuzzy indexes are experimental and opt-in, with no confidentiality claim. Nothing is approved for production use, and no configuration is leakage-free. See [Status and limits](status.md).

## What EFS is not

EFS does not offer zero-leakage search. Any index that lets a server find candidates reveals something to whoever can read the index: for example which records share a token, how often tokens occur, and which records a query touches. How much that matters depends on your data and your attacker; the evaluated attacker models and findings are summarized in the repository's THREAT_MODEL.md.

## Where things are

- Source and issue tracker: [LunaticConglomerateLLC/encrypted-fuzzy-search](https://github.com/LunaticConglomerateLLC/encrypted-fuzzy-search).
- Maven coordinates (not yet published): group `com.wearelunatic`, artifact IDs `efs-*`, Java packages under `com.wearelunatic.efs`.
- Design decisions: [architecture decision records](adr/README.md).
