#!/bin/bash
set -euo pipefail
umask 077
export OMP_NUM_THREADS=8 OMP_MAX_ACTIVE_LEVELS=1 OPENBLAS_NUM_THREADS=1
chain=$1
exec 8>>../../heavy.lock
flock 8
../../../py/bin/python ../player-wide/sql.py "$chain" prepare
for rule in 2 3; do ../raises/check "$chain-$rule" "$rule"; done
echo "Prepared $chain"
