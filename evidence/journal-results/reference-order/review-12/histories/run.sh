#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
exec 9>../../heavy.lock
flock 9
if [[ $# == 0 ]]; then set -- passage timing identity overlap subsets flat; fi
for stage in "$@"; do
    for chain in BTC BCH; do
        if [[ "$stage" == flat && "$chain" == BTC ]]; then continue; fi
        ../../../py/bin/python stage.py "$chain" "$stage"
    done
done
echo Completed
