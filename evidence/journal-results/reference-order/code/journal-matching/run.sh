#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
chain=$1
shift
for task in "$@"; do
    echo "$(date -u) $task"
    bash stage.sh "$chain" "$task" >"$chain-$task.log" 2>&1 || { tail -40 "$chain-$task.log";exit 1; }
    grep -E 'Elapsed|Maximum resident|Exit status' "$chain-$task.log"
done
