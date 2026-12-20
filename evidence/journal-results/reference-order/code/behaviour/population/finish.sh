#!/bin/bash
set -euo pipefail
umask 077
trap 'rc=$?; echo "$rc" >finish.exit' EXIT
until test -s population.exit; do sleep 5; done
test "$(cat population.exit)" = 0
export MPLCONFIGDIR="$PWD/mpl" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
python=../../../../py/bin/python
flock ../../../heavy.lock /usr/bin/time -v "$python" -B display.py
for sample in BCH-base BCH BCH-unresolved; do
    "$python" -B figure3.py "$sample"
done
sha256sum */*.csv */*.pdf >outputs.sha256
sha256sum -c --quiet outputs.sha256
