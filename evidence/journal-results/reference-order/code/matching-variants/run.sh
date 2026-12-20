#!/bin/bash
set -euo pipefail
umask 077
export OMP_NUM_THREADS=8 OMP_MAX_ACTIVE_LEVELS=1 OPENBLAS_NUM_THREADS=1
# A fresh run is a sibling of the frozen bet-matching directory.
if [[ ! -e original ]]; then
    ln -s ../bet-matching original
    for name in prior ledger baseline; do ln -s "original/$name" "$name"; done
    bash code/setup.sh
fi
bash code/build.sh
g++ -std=c++17 -O3 -march=native -ftrapv code/test.cpp -o test
./test
for s in reference latest shuffled; do
    for c in BTC BCH; do
        for v in reverse hash accuracy; do
            echo "$(date -u) starting $v $s $c"
            (cd "$v"; bash code/case.sh "$s" "$c" "$v")
            echo "$(date -u) passed $v $s $c"
        done
    done
done
bash code/export.sh
