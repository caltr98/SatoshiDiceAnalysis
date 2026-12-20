#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
wait_for_events() {
    until [ -s "../logs/$1.exit" ]; do sleep 1; done
    test "$(cat "../logs/$1.exit")" = 0
}
wait_for_events events
bash run.sh BCH order nodes scan members profit
wait_for_events unresolved
bash run.sh BCH variants payments check
bash run.sh BTC payments
