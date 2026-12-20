#!/bin/bash
set -euo pipefail
s=$1; c=$2; v=$3
prefix="$s/$c"
stage() {
    flock ../../heavy.lock ../../../py/bin/python code/stage.py "$s" "$c" "$1" > "$prefix-$1.log" 2>&1 || { tail -18 "$prefix-$1.log"; exit 1; }
}
flock ../../heavy.lock ../match "$prefix" "$v"
stage prepare
for k in 2 3; do flock ../../heavy.lock ../check "$prefix-$k" "$k"; done
stage results
stage audit
stage links
