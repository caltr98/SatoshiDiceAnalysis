#!/bin/bash
set -euo pipefail
umask 077
mkdir -p results
flock ../../heavy.lock ../../../py/bin/python -c "import duckdb;print(duckdb.sql(open('validate.sql').read()).fetchall())"
flock ../../heavy.lock ../../../py/bin/python -c "import duckdb;print(duckdb.sql(open('evidence.sql').read()).fetchall())"
