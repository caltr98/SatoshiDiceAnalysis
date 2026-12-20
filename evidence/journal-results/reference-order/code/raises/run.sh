#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
exec 9>>../../heavy.lock
flock 9
export OMP_NUM_THREADS=$(nproc) OMP_MAX_ACTIVE_LEVELS=1
g++ -std=c++17 -O3 -march=native -ffp-contract=off -fopenmp -I../baseline/src -I../baseline/audit check.cpp -o check
/usr/bin/time -v ./check "$1"
