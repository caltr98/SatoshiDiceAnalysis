#!/bin/bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
source_dir=${1:-"$here/../../code/matching"}
work=$(mktemp -d)
trap 'rm -f "$work"/{match,sample/bets.{csv,txt},sample/bets-ties.csv,results/sample-bets-matches.csv}; rmdir "$work"/{sample,results} "$work"' EXIT
mkdir "$work/sample" "$work/results"
g++ -std=c++17 -O3 -fopenmp -ftrapv -ffp-contract=off "$source_dir/main.cpp" -o "$work/match"
cd "$work"
cp "$here/bets.txt" sample/
OMP_NUM_THREADS=8 ./match sample/bets
diff -u "$here/expected.csv" sample/bets.csv
cat sample/bets.csv
