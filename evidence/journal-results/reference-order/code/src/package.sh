#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
for job in screen rivals attribution ledger events unresolved BTCraise_input BCHraise_input BTCraises BCHraises bounds_inputs bounds_tags bounds_summary sensitivity verify_release multi; do
    test "$(cat "logs/$job.exit")" = 0
done
(cd behaviour/population && sha256sum --quiet -c outputs.sha256)
files=(qa/{attribution,ledger,BTC-raises,BCH-raises,BTC-dalembert-raises,BCH-dalembert-raises,BTC-certainty,BCH-certainty,BTC-invariant-gain,BCH-invariant-gain,BCH-invariant,BCH-enumeration}.csv strategy/{BTC,BCH}-{streaks,parallel-streaks,parallel-payments,payments,overlap,flat-overlap,eligibility,qa,targets,grid}.csv strategy/BTC-invariant.csv strategy/BCH-{side-variants,variants}.csv behaviour/{BTC,BCH,BCH-unresolved}/{next,players,contrasts,model_support,evidence}.csv behaviour/BCH/id-{all,pairs}.csv behaviour/population/{BTC,BCH,BCH-unresolved}/{table,population,intervals,concentration}.csv behaviour/population/BCH/identities.csv flows/revised/{wager-flows,bounds,controls,BCH_variants,BCH_ledger_bridge}.csv qa/{BTC,BCH}-{multi,multi-pairs}.csv strategy/{BTC,BCH}-{parallel-audit,bands}.csv strategy/figures/{BTC,BCH}-endpoints.csv behaviour/{BTC,BCH}/{comparison,baseline}.csv behaviour/{BTC,BCH}-baseline/{contrasts,model_support}.csv behaviour/BCH-sensitivity.csv behaviour/BTC/BTC-first-reuse.csv behaviour/BCH/BCH-first-reuse.csv behaviour/population/BCH/BCH-calibration.csv behaviour/population/BTC/BTC-calibration.csv qa/events-BCH.csv)
# Build the review from the same selected output directory as Figures 5 and 6.
selected=../raised-streaks
review=$selected/review
mkdir -p "$review/qa" "$review/strategy/figures"
for chain in BTC BCH; do
    cp "strategy/$chain-streaks.csv" "$review/qa/$chain-candidates.csv"
    cp "$selected/strategy/$chain-selection.csv" "$review/strategy/"
    files+=("qa/$chain-candidates.csv" "strategy/$chain-selection.csv")
done
for f in "${files[@]}"; do
    case "$f" in
        qa/*-candidates.csv|strategy/*-selection.csv) continue ;;
        strategy/*-streaks.csv|strategy/*-payments.csv|strategy/*-overlap.csv|strategy/*-targets.csv|\
        strategy/*-qa.csv|strategy/*-bands.csv|strategy/*-grid.csv|strategy/figures/*-endpoints.csv)
            input=$selected/$f ;;
        *) input=$f ;;
    esac
    install -D -m 600 "$input" "$review/$f"
done
cp README.md "$review/"
(
cd "$review"
for f in "${files[@]}"; do test -s "$f"; done
if grep -El '(^|,)(txid|bet_txid|sender|actor|event_id|whole_key|token|bet_vout|address|game_id)(,|$)|[0-9a-fA-F]{64}' "${files[@]}"; then exit 1; fi
printf '%s\n' README.md "${files[@]}" | LC_ALL=C sort -u >review.list
xargs -d '\n' sha256sum <review.list >results.sha256
sha256sum --quiet -c results.sha256
{ cat review.list; echo results.sha256; } | zip -q -X - -@ >journal-review.zip.tmp
unzip -tq journal-review.zip.tmp
mv journal-review.zip.tmp ../journal-review.zip
cp results.sha256 ../
)
cp "$selected/results.sha256" .
cp "$selected/journal-review.zip" .
find src raises behaviour flows strategy bounds -type f \( -name '*.sh' -o -name '*.cpp' -o -name '*.hpp' -o -name '*.py' -o -name '*.sql' -o -name 'README.md' \) >source.list
printf '%s\n' README.md REPRODUCE.md behaviour/population/expected.csv >>source.list
LC_ALL=C sort -u -o source.list source.list
xargs -d '\n' sha256sum <source.list >code.sha256
sha256sum --quiet -c code.sha256
tar -czf journal-source.tar.gz code.sha256 -T source.list
tar -dzf journal-source.tar.gz
sha256sum ledger/{BCH,BCH-unresolved,BTC}{,-events}.parquet payments/{selected,additional}.parquet \
 strategy/{BTC,BCH}-{kept,members}.parquet bounds/BCH/checked.parquet strategy/BTC-invariant.parquet \
 raises/{BTC,BCH}-labels.parquet behaviour/{BTC,BCH,BCH-unresolved}/responses.parquet \
 raises/check strategy/{main,kahn} behaviour/model baseline/trajectory-bounds-20261216/fixed \
 baseline/distinguishing-5pct-20261216/tighter/membership ../raised-streaks/strategy/{BTC,BCH}-{kept,members,hits}.parquet \
 ../raised-streaks/strategy/figures/{budget_targets,fixed_comparison}.pdf \
 behaviour/population/BCH/address_calibration.pdf flows/revised/wager-flows.pdf >private.sha256
sha256sum --quiet -c private.sha256
sha256sum journal-review.zip journal-source.tar.gz code.sha256 private.sha256 results.sha256 >release.sha256
sha256sum -c release.sha256
wc -l code.sha256 private.sha256 results.sha256
