#!/bin/bash
set -euo pipefail
umask 077
export OMP_NUM_THREADS=8 OMP_MAX_ACTIVE_LEVELS=1
for scenario in reference latest shuffled; do
    for chain in BTC BCH; do
        flock ../heavy.lock ../../py/bin/python code/stage.py "$scenario" "$chain" prepare
        for rule in 2 3; do
            flock ../heavy.lock ./check "$scenario/$chain-$rule" "$rule"
        done
        echo "Certified: $scenario $chain"
    done
done
