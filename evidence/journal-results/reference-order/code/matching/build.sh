#!/bin/bash
set -euo pipefail
flags=(-std=c++17 -O3 -march=native -fopenmp -ftrapv -ffp-contract=off)
g++ "${flags[@]}" code/main.cpp -o match
g++ "${flags[@]}" -Ibaseline/src -Ibaseline/audit code/check.cpp -o check
