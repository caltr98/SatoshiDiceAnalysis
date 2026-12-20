#!/bin/bash
# Overlay on the release results. Include only public aggregate CSVs and plots.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
out=publication
mkdir -p "$out/results/strategy/figures" "$out/results/qa" "$out/figures"
for chain in BTC BCH; do
    cp strategy/"$chain"-{streaks,selection,bands,grid,targets,qa,overlap,flat-overlap,payments,sensitivity,order-audit}.csv "$out/results/strategy/"
    cp strategy/figures/"$chain"-endpoints.csv "$out/results/strategy/figures/"
    cp strategy/"$chain"-{certainty,raises,dalembert-raises,switches}.csv "$out/results/qa/"
    cp strategy/"$chain"-candidate-results.csv "$out/results/qa/$chain-candidates.csv"
done
cp strategy/BTC-ambiguity.csv "$out/results/strategy/"
cp strategy/figures/{budget_targets,fixed_comparison}.pdf "$out/figures/"
(cd "$out" && sha256sum results/strategy/*.csv results/strategy/figures/*.csv results/qa/*.csv figures/*.pdf > files.sha256)
(cd "$out" && tar -czf ../overlay.tar.gz files.sha256 results/strategy/*.csv results/strategy/figures/*.csv results/qa/*.csv figures/*.pdf)
