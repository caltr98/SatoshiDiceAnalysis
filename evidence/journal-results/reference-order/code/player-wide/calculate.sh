#!/bin/bash
set -euo pipefail
umask 077
chain=$1
scenario=$2
export OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=1
query() {
    flock ../../heavy.lock /usr/bin/time -v ../../../py/bin/python ../player-wide/sql.py "$chain" "$1"
}
query summarize
if [[ $scenario == address ]]; then query address; fi
if [[ $scenario == reference ]]; then
    query verify
    bash run.sh "$chain" profit payments flat_overlap check
    query reconcile
fi
echo "Calculated $chain $scenario"
