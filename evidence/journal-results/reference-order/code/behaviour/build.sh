#!/bin/bash
set -euo pipefail
mkdir -p src scratch
sed -e 's/SET threads=8;/SET threads=2;/' -e "s/SET memory_limit='64GiB';/SET memory_limit='4GB';/" ../previous/src/config.sql >src/config.sql
lib=$(realpath ../../../env/python/cpython-3.11.18-linux-x86_64-gnu/lib)
duckdb=$(realpath ../../../py/lib/python3.11/site-packages/_duckdb.cpython-311-x86_64-linux-gnu.so)
g++ -std=c++17 -O3 -fopenmp -ffp-contract=off -I../previous/audit model.cpp -o model "$duckdb" -L"$lib" -Wl,-rpath,"$lib" -Wl,--no-as-needed -lpython3.11 -lcrypto -pthread
