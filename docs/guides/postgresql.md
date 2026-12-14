# PostgreSQL integration

`postgres-adapter` stores encrypted record envelopes in `efs_encrypted_records` and protected tokens in `efs_protected_tokens`. It stores neither original field values nor raw n-grams. Writes replace a record and its postings in a transaction. Queries scope candidates by tenant, field, key version, token strategy, and token format.

## Application integration

- Apply the adapter's schema using the application's migration process, and review schema changes before deployment.
- Use TLS, least-privilege database roles, restricted network access, encrypted backups, and a retention policy appropriate for ciphertext and index tokens.
- Keep root keys in an application-managed secret store or KMS-compatible service. EFS does not store keys in PostgreSQL.
- Authorize the tenant and field in application code before calling EFS. Database scoping is defense in depth, not application authorization.
- Keep plaintext, normalized forms, tokens, and secrets out of logs, traces, database query logs, and metrics.
- Treat the database's equality, frequency, overlap, identifiers, and access-pattern leakage as in scope. See the [security guide](../security/index.md).

The adapter's schema initializer is useful in tests and local examples. For production, run versioned migrations under the application's change controls rather than asking each service instance to create tables at startup.
