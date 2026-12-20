#!/bin/bash
# Entry point from the fresh variable-multiplier run root. See REPRODUCE.md.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
export OMP_NUM_THREADS=8 OMP_MAX_ACTIVE_LEVELS=1 OPENBLAS_NUM_THREADS=1
bash player-wide/setup.sh
for scenario in reference address latest shuffled; do
    dir=$scenario
    if [[ $scenario == reference ]]; then dir=strategy; fi
    scope=player
    if [[ $scenario == address ]]; then scope=address; fi
    for chain in BTC BCH; do
        (
            cd "$dir"
            if [[ $scenario == latest || $scenario == shuffled ]]; then
                flock ../../heavy.lock /usr/bin/time -v ../../../py/bin/python ../player-wide/alter.py "$chain" "$scenario"
            fi
            flock ../../heavy.lock ../strategy/main "$chain" "$scope"
            bash ../player-wide/prepare.sh "$chain"
            bash ../player-wide/calculate.sh "$chain" "$scenario"
        )
    done
done
bash player-wide/replay.sh
bash strategy/figures/build.sh
cd strategy
for chain in BTC BCH; do
    flock ../../heavy.lock ../../../py/bin/python ../player-wide/sql.py "$chain" combine
done
flock ../../heavy.lock ../../../py/bin/python ../player-wide/sql.py BTC ambiguity
