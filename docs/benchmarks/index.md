# Benchmark method and interpretation

Published EFS reports contain two kinds of performance measurements. PostgreSQL load measurements compare the full Java and PostgreSQL search path with a plaintext control. Java Microbenchmark Harness (JMH) measurements show the cost of individual language transforms. Both use synthetic data; neither predicts production service performance.

## PostgreSQL load benchmark

The full-path comparison measures `EFS_FULL`, which encrypts payloads and stores keyed n-gram postings, alongside `PLAINTEXT_CONTROL`, which stores generated plaintext and raw n-grams. The plaintext mode exists only as a performance reference; it is not an alternative security design. Both modes use synthetic records and labeled queries.

The published profile uses 600 generated records, a candidate limit of 100, four concurrent clients, a five-second warmup, and a 30-second measurement period. Ten percent of its queries are designed to return no matches. These choices make reports comparable to one another; they are not a workload recommendation.

The report includes warm p50/p95/p99 latency, completed queries per second, failures and timeouts, indexing throughput, correctness, candidate-limit saturation, JVM and PostgreSQL context, and relation sizes. It identifies the measured revisions and workload. Different machines, database settings, and system load can change the timing.

Published reports contain aggregate measurements, synthetic-workload settings, and runtime metadata. They do not describe customer workloads and should never contain customer values, query text, keys, or protected tokens.

## Multilingual JMH profile

JMH measures provider transformation cost on small synthetic text examples. Throughput and sample-time percentiles are reported separately for each configured language tag. These numbers exclude database retrieval, token generation, encryption, decryption, final scoring, and application network overhead. They are not end-to-end search latency.

## Read results with the accuracy data

- Candidate recall and candidate precision describe retrieval before decryption and final scoring.
- Final precision and recall describe accepted results after the configured scorer and threshold.
- Candidate-limit saturation shows how often retrieval reached its cap. A saturated result may have omitted matches.
- Storage sizes depend on the synthetic corpus and PostgreSQL configuration. Logical token bytes and relation sizes are different measures.
- Timing deltas are informational. No throughput, latency, encryption-overhead, or capacity threshold has been established for production use.

Read performance together with matching accuracy and candidate volume. High final precision on one fixture does not make low candidate precision or frequent candidate-limit saturation harmless. The [latest published reports](latest.md) include the measured revisions and runtime settings. Use the results to frame an evaluation with representative, approved data; do not treat them as a capacity plan or service-level commitment.
