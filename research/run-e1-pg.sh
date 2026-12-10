#!/bin/sh
# Pooled, memory-tuned PostgreSQL E1 runs. Start the database first:
#   docker compose -f compose.research.yaml up -d --wait
cd "$(dirname "$0")"
export EFS_TEST_JDBC_URL=jdbc:postgresql://localhost:54330/efs_test
export EFS_PG_CONTAINER=efs-research-postgres-postgres-1
export EFS_THROUGHPUT_SECONDS=10 EFS_UPDATE_OPS=200 JAVA_OPTS="-Xmx12g"
BIN=build/install/efs-research/bin/efs-research
$BIN e1 surnames 100000 20261019 200 ngram-pg,del1-pg,del2-pg
$BIN e1 given 100000 20261019 200 ngram-pg,del1-pg,del2-pg
$BIN e1 fullnames 100000 20261019 100 ngram-pg,del1-pg
