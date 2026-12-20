#!/bin/bash
set -euo pipefail
umask 077
for scenario in reference latest shuffled; do
    for chain in BTC BCH; do
        flock ../heavy.lock ../../py/bin/python code/stage.py "$scenario" "$chain" input
        echo "Inputs ready: $scenario $chain"
    done
done
