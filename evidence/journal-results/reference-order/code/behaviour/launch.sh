#!/bin/bash
set -euo pipefail
umask 077
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
exec 8>>../../heavy.lock
flock 8
date -u
"$@"
date -u
