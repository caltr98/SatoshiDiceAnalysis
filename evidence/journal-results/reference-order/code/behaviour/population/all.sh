#!/bin/bash
set -euo pipefail
umask 077
trap 'rc=$?; echo "$rc" >population.exit' EXIT
for sample in "$@"; do
    flock ../../../heavy.lock /usr/bin/time -v ../../../../py/bin/python -B population.py "$sample" >"$sample.log" 2>&1
done
