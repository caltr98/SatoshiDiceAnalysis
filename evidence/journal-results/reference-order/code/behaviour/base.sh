#!/bin/bash
set -euo pipefail
for chain in BTC BCH; do
    out=$chain-baseline
    mkdir -p "$out"
    ./model "../previous/history/study/${chain}_utxo.parquet" "$out"
    grep ',L1-W1,' "$out"/contrasts.csv
    grep "^${chain}_utxo,raise,L1-W1," ../previous/history/study/contrasts.csv || true
done
