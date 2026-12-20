#!/bin/bash
set -euo pipefail
umask 077
for chain in BTC BCH; do
    cp "prior/strategy/$chain-sensitivity.csv" "results/$chain-published.csv"
    cp "prior/strategy/figures/$chain-endpoints.csv" "results/$chain-published-endpoints.csv"
    cp "prior/strategy/$chain-grid.csv" "results/$chain-grid.csv"
done
flock ../heavy.lock ../../py/bin/python code/compare.py
(cd results && sha256sum *.csv > aggregates.sha256)
tar czf aggregates.tar.gz results/*.csv results/aggregates.sha256
