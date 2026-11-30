# Architecture

EFS separates cryptographic operations, search planning, language transforms, and storage. PostgreSQL and Spring Boot are optional integrations around the Java-first search API.

```text
Java/Kotlin application ── EFS search service ── PostgreSQL adapter (optional)
                                   │
                                   ├── field encryption and scoped key derivation
                                   ├── normalization and protected token strategies
                                   └── candidate verification in application memory

Optional Spring Boot configuration wires the application beans.
```

| Component | Responsibility | When it is used |
| --- | --- | --- |
| Cryptography and key derivation | AES-GCM field encryption, scoped key derivation, and exact or n-gram token generation. | Required by the search service. |
| Search service | Strategy selection, candidate planning, accuracy contracts, and final scoring. | Required for indexing and search. |
| Language transforms | Unicode normalization and explicit, versioned language variants. | Normalization is part of search; language providers are opt-in. |
| PostgreSQL adapter | Stores encrypted records and protected tokens. | Use when PostgreSQL is the backing store. |
| Spring Boot integration | Configures application beans when the required dependencies are present. | Optional for Spring Boot applications. |

## Write and search path

1. The caller authorizes a write and supplies plaintext and a key ID.
2. EFS normalizes the text, generates protected tokens, encrypts the field, and stores ciphertext plus tokens.
3. A query repeats the configured transform and token generation under the same tenant, field, and key scope.
4. PostgreSQL returns a bounded candidate list from token matches.
5. EFS decrypts authorized candidates and scores them in application memory.
6. The caller receives matched results and, for the accuracy-contract API, metadata about candidate completeness and limit saturation.

The database never needs the root key to match tokens. The application must still protect the keys, plaintext, and query path.

## Compatibility

The API targets Java 21 and can be called from Kotlin. Transform IDs and token/ciphertext versions are persisted metadata; changing a transform or format can require reindexing or migration. See [availability and installation](../getting-started/installation.md) for the current distribution status.
