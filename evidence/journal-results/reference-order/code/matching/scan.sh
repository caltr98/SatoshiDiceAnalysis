#!/bin/bash
set -euo pipefail
umask 077
export OMP_NUM_THREADS=8 OMP_MAX_ACTIVE_LEVELS=1
for scenario in reference latest shuffled; do
    for chain in BTC BCH; do
        flock ../heavy.lock /usr/bin/time -v ./match "$scenario/$chain"
        echo "Scan ready: $scenario $chain"
    done
done
