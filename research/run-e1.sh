#!/bin/sh
# Sequential E1 runs on an otherwise idle machine. Usage: run-e1.sh
cd "$(dirname "$0")"
SYS=decrypt-1t,decrypt-par,plain-scan,lucene-50,lucene-1024,lucene-const,ngram-pg,ngram-mem,del1-pg,del2-pg
for spec in "surnames 10000" "given 10000" "surnames 100000" "given 100000"; do
  set -- $spec
  build/install/efs-research/bin/efs-research e1 "$1" "$2" 20261019 200 $SYS
done
