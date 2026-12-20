#!/bin/bash
set -euo pipefail
c=$1
case "$c" in BTC|BCH|BCH-unresolved) ;; *) exit 2 ;; esac
test -s "../ledger/$c-events.parquet"
chain=${c%%-*}
test -s "../strategy/$chain-order.parquet"
run_stage() {
    /usr/bin/time -v ../../../py/bin/python -B run.py "$c" "$@"
}
run_stage actions reuse
bash post.sh "$c"
if [ "$chain" = BCH ]; then
    run_stage diagnostic
    cat "$c"/id-pairs.csv
fi
run_stage availability "match-$chain" proof
run_stage verify
cat "$c/$chain-first-reuse.csv" "$c/evidence.csv"
sha256sum "$c/"*.csv "$c/"*.parquet >"$c.sha256"
