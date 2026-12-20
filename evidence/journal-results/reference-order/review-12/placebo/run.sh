#!/bin/bash
set -euo pipefail
umask 077
export OMP_NUM_THREADS=8 OMP_MAX_ACTIVE_LEVELS=1 OPENBLAS_NUM_THREADS=1
src=../../bet-matching/code
# Remove only the two post-solve ambiguity diagnostics. All decisions are final by then.
sed 's/error+b.error/error==0 ? b.error : b.error==0 ? error : error+b.error/' "$src/flow.hpp" > flow.hpp
sed '/step.result.multiple=step.result.tied || net.alternative/d; /step.result.tied=net.alternative/d' "$src/match.hpp" > matching.hpp
sed 's/std::set<std::tuple<Mask,int,int,int,bool>> visited;/States visited;/; /^#include "scan.hpp"/d; /^int main(/,$d' "$src/check.cpp" > raise.hpp
g++ -std=c++17 -O3 -march=native -fopenmp -ftrapv -ffp-contract=off -I"$src" placebo.cpp -o placebo
for chain in BTC BCH;do
    echo "$chain"
    ./placebo "$chain"
done
echo complete
