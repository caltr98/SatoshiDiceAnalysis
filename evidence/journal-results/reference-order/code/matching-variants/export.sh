#!/bin/bash
set -euo pipefail
umask 077
for v in original reverse hash accuracy; do
    for s in reference latest shuffled; do
        for c in BTC BCH; do
            for row in summary matches recovery targets certification ambiguity overlap; do
                cp "$v/results/$s-$c-$row.csv" "results/$v-$s-$c-$row.csv"
            done
            if [[ "$v" != original ]]; then cp "$v/results/$s-$c-links.csv" "results/$v-$s-$c-links.csv"; fi
        done
    done
done
../../py/bin/python - <<'PY'
import duckdb
duckdb.sql("copy (select 'BTC' as chain,* from 'original/results/BTC-published.csv' union all select 'BCH',* from 'original/results/BCH-published.csv') to 'results/published.csv' (header)")
PY
flock ../heavy.lock ../../py/bin/python code/compare.py
(cd results && sha256sum *.csv > aggregates.sha256)
sha256sum code/* > remote.sha256
tar czf aggregates.tar.gz results/*.csv results/aggregates.sha256
