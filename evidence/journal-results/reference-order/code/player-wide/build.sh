#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/../strategy"
mkdir -p src
python_lib=$(realpath ../../../env/python/cpython-3.11.18-linux-x86_64-gnu/lib)
duckdb=$(realpath ../../../py/lib/python3.11/site-packages/_duckdb.cpython-311-x86_64-linux-gnu.so)
opts=(-std=c++17 -O3 -fopenmp -ffp-contract=off -I../baseline/audit -I../baseline/src -I../baseline/trajectory-bounds-20261216)
libs=("$duckdb" -L"$python_lib" -Wl,-rpath,"$python_lib" -Wl,--no-as-needed -lpython3.11 -pthread)
g++ "${opts[@]}" kahn.cpp -o kahn
g++ "${opts[@]}" -ftrapv ../player-wide/variable.cpp -o main "${libs[@]}"
