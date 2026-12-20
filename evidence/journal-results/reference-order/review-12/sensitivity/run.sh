#!/usr/bin/env bash
# Run in validation/review-12/sensitivity on Satoshi.
set -euo pipefail
umask 077
export OMP_NUM_THREADS=8 OMP_MAX_ACTIVE_LEVELS=1 OPENBLAS_NUM_THREADS=1
root=$PWD
original=$(realpath ../../bet-matching)
python=$(realpath -s ../../../py/bin/python)
lock=$root/../../heavy.lock
run_stage() {
    flock "$lock" "$python" code/stage.py reference BCH "$1"
}

mkdir -p code results
ln -sfn "$original/baseline" baseline
for source in main.cpp check.cpp flow.hpp match.hpp; do
    ln -sf "$original/code/$source" "code/$source"
done
flock "$lock" bash "$original/code/build.sh"
for source in stage.py prepare.sql results.sql audit.sql; do
    ln -sf "$original/code/$source" "code/$source"
done
for test in without_recovered censored; do
    mkdir -p "$test"
    cd "$root/$test"
    for input in prior ledger baseline; do
        ln -sfn "$original/$input" "$input"
    done
    ln -sfn "$original" reference_run
    ln -sfn "$root/code" code
    sed "s/@TEST@/$test/g" "$root/inputs.sql" >code/restrict.sql
    run_stage restrict
    flock "$lock" "$root/match" reference/BCH
    run_stage prepare
    for rule in 2 3; do
        flock "$lock" "$root/check" "reference/BCH-$rule" "$rule"
    done
    run_stage results
    run_stage audit
    ln -sf "$root/compare.sql" code/stability.sql
    run_stage stability
    for output in summary targets removed stability; do
        cp "results/reference-BCH-$output.csv" "$root/results/$test-$output.csv"
    done
    cd "$root"
done
ln -sfn "$original" reference_run
ln -sf "$root/report.sql" code/report.sql
run_stage report
echo "BCH checks passed"
