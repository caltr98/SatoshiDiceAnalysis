#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
for dir in strategy address latest shuffled; do
    for chain in BTC BCH; do
        (cd "$dir"; flock ../../heavy.lock ../../../py/bin/python ../player-wide/sql.py "$chain" replay > "$chain-replay.log" 2>&1)
        echo "Reconciled $dir $chain"
    done
done
