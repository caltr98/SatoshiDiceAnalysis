#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
mkdir -p strategy/figures
for dir in strategy address latest shuffled; do
    mkdir -p "$dir/spill/tmp" "$dir/src"
    if [[ $dir != strategy ]]; then cp strategy/src/config.sql "$dir/src/"; fi
    cp player-wide/steps.sql "$dir/steps.sql"
done
cp player-wide/{flat_overlap,check}.sql strategy/
bash player-wide/build.sh
g++ -std=c++17 -O3 -march=native -ffp-contract=off -fopenmp -Ibaseline/src -Ibaseline/audit -ftrapv player-wide/check.cpp -o raises/check
for chain in BTC BCH; do
    ln -sfn "../candidate/strategy/$chain-player.parquet" "strategy/$chain-input.parquet"
    ln -sfn "../candidate/strategy/$chain-address.parquet" "address/$chain-input.parquet"
    ln -sfn "../candidate/strategy/$chain-tokens.parquet" "strategy/$chain-tokens.parquet"
    ln -sfn "$chain-input.parquet" "strategy/$chain-nodes.parquet"
done
