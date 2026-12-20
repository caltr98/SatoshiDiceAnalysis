#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
chain=$1
task=$2
export OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=1 OMP_MAX_ACTIVE_LEVELS=1
case "$task" in
 order) cd ..; exec flock ../heavy.lock /usr/bin/time -v ../../py/bin/python strategy/order.py "$chain" ;;
 scan) exec flock ../../heavy.lock /usr/bin/time -v ./main "$chain" ;;
 *) exec flock ../../heavy.lock /usr/bin/time -v ../../../py/bin/python query.py "$chain" "$task" ;;
esac
