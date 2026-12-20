#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
mkdir -p figures spill/tmp
for c in BTC BCH; do
    bash run.sh "$c" select profit payments flat_overlap figure_inputs
    cp "$c-grid.csv" "$c-curves.parquet" figures/
done
(cd figures && bash render.sh)
