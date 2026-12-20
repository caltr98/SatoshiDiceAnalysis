#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
for chain in BTC BCH; do
    bash run.sh "$chain" figure_inputs
    cp "$chain-grid.csv" "$chain-curves.parquet" figures/
done
cd figures
bash render.sh
