#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
job=$1
trap 'rc=$?; echo $rc > "logs/$job.exit"' EXIT
date -u
exec 8>>../heavy.lock
flock 8
date -u
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=$(nproc) OMP_MAX_ACTIVE_LEVELS=1
/usr/bin/time -v ../../py/bin/python -Bu src/run_sql.py "$job"
date -u
