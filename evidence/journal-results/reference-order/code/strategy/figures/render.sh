#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export MPLCONFIGDIR="$PWD/mpl"
export SOURCE_DATE_EPOCH=$(stat -c %Y ../BCH-kept.parquet)
for file in filtered_plot.py figures.py; do
    flock ../../../heavy.lock /usr/bin/time -v ../../../../py/bin/python "$file"
done
sha256sum *.pdf
