#!/bin/bash
# Start in a fresh sibling of variable-multiplier on Satoshi.
set -euo pipefail
umask 077
export OMP_NUM_THREADS=8 OMP_MAX_ACTIVE_LEVELS=1 OPENBLAS_NUM_THREADS=1
ln -s ../variable-multiplier prior
ln -s prior/baseline baseline
ln -s prior/ledger ledger
bash code/build.sh
g++ -std=c++17 -O3 -march=native -ftrapv code/test.cpp -o test
./test
bash code/inputs.sh
bash code/scan.sh
bash code/certify.sh
for scenario in reference latest shuffled; do
    for chain in BTC BCH; do
        for stage in results audit; do
            flock ../heavy.lock ../../py/bin/python code/stage.py "$scenario" "$chain" "$stage"
        done
    done
done
bash code/export.sh
