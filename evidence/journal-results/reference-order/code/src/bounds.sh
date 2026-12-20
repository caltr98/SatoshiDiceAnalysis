#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
trap 'echo $? >logs/bounds.exit' EXIT
export OMP_NUM_THREADS=$(nproc) OPENBLAS_NUM_THREADS=1 OMP_MAX_ACTIVE_LEVELS=1 OMP_STACKSIZE=64M
bash src/execute.sh bounds_inputs
cd bounds
cp ../baseline/trajectory-bounds-20261216/{cash,nodes}.sql .
cp ../baseline/trajectory-bounds-20261216/BCH/grid.csv BCH/
flock ../../heavy.lock /usr/bin/time -v ../baseline/distinguishing-5pct-20261216/tighter/membership BCH
cd ..
bash src/execute.sh bounds_tags
cd bounds
sed 's@inputs.parquet@tagged.parquet@g' ../baseline/trajectory-bounds-20261216/nodes.sql > nodes.sql
flock ../../heavy.lock /usr/bin/time -v ../baseline/trajectory-bounds-20261216/fixed BCH
cd ..
bash src/execute.sh bounds_summary
