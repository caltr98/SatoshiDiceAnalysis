#!/bin/bash
# Run from the candidate project after both raise audits. Keep its artifacts intact.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
root=$PWD
out=$root/../raised-streaks
mkdir "$out"
mkdir -p "$out/strategy/figures" "$out/strategy/spill/tmp" "$out/qa"
ln -s "$root" "$out/candidate"
for dir in ledger baseline; do ln -s "$root/$dir" "$out/$dir"; done
cp strategy/{*.sql,*.sh,query.py} "$out/strategy/"
cp -r strategy/src "$out/strategy/"
cp strategy/figures/{*.py,*.sh} "$out/strategy/figures/"
cd "$out/strategy"
for chain in BTC BCH; do
    for item in parallel-members tokens nodes; do
        ln -s "$root/strategy/$chain-$item.parquet" .
    done
    bash run.sh "$chain" select_raised profit payments flat_overlap check audit_raised
done
bash figures/build.sh
