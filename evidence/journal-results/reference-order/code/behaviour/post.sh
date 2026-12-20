#!/bin/bash
set -euo pipefail
c=$1
/usr/bin/time -v ../../../py/bin/python -B run.py "$c" describe
/usr/bin/time -v ./model "$c/responses.parquet" "$c"
cat "$c"/{next,players,model_support,comparison}.csv
grep ',L1-W1,' "$c"/contrasts.csv
