#!/bin/sh
# Persistent deletion r=1 at 1,000,000 synthetic full names (pooled client, tuned PostgreSQL container).
# Requires: docker compose -f compose.research.yaml up -d --wait
cd "$(dirname "$0")"
export EFS_TEST_JDBC_URL=jdbc:postgresql://localhost:54330/efs_test
export EFS_PG_CONTAINER=efs-research-postgres-postgres-1
export EFS_THROUGHPUT_SECONDS=10 EFS_UPDATE_OPS=200 JAVA_OPTS="-Xmx12g"
build/install/efs-research/bin/efs-research e1 fullnames 1000000 20261019 100 del1-pg
