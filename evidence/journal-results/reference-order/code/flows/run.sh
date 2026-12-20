#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
case "${1-}:${2-}" in
  previous:BTC|previous:BCH|revised:BTC|revised:BCH) ;;
  *) echo 'Usage: bash run.sh previous|revised BTC|BCH' >&2; exit 2 ;;
esac
mkdir -p "$1"
exec 9<>../../heavy.lock
flock -x 9
../../../py/bin/python -Bu run.py "$1" "$2"
