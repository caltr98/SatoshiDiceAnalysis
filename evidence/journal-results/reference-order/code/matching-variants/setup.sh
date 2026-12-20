#!/bin/bash
set -euo pipefail
umask 077
for name in reverse hash accuracy; do
    mkdir -p "$name"/{results,reference,latest,shuffled}
    for path in prior original ledger baseline code; do ln -s "../$path" "$name/$path"; done
    for s in reference latest shuffled; do
        for c in BTC BCH; do
            for ext in txt parquet; do ln -s "../../original/$s/$c.$ext" "$name/$s/$c.$ext"; done
        done
    done
done
mkdir -p results
for c in BTC BCH; do
    flock ../heavy.lock ../../py/bin/python code/stage.py reference "$c" priorities
done
