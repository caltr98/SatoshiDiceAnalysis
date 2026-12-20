#!/bin/bash
set -euo pipefail
umask 077
trap 'rc=$?; echo "$rc" >both.exit' EXIT
for prerequisite in events unresolved; do
    test "$(cat ../logs/$prerequisite.exit)" = 0
done
test -s ../strategy/BCH-order.parquet
for sample in BCH BCH-unresolved; do
    bash launch.sh bash full.sh "$sample" >"$sample.log" 2>&1
    sha256sum --quiet -c "$sample.sha256"
done
bash launch.sh ../../../py/bin/python -B run.py BCH sensitivity >sensitivity.log 2>&1
cat BCH-sensitivity.csv
