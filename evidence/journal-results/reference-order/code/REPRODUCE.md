# Reproducing the journal analysis on Satoshi

This is an incremental analysis against the frozen private inputs. The source archive includes the changed stages, launchers, plotters and checks. It requires the existing Python environment, prior sources, binaries and chain extracts. Keep individual records and logs private. The review ZIP contains aggregate tables only.

## Dependencies and execution

Start in a fresh sibling of the existing runs under work/identity-980113/validation. Extract the source archive there. Use the existing ../../py environment. Retain the source directories in the archive and set up these links and empty output directories.

```bash
set -euo pipefail
umask 077
mkdir -p payments ledger scratch logs qa history bounds/{BCH,spill} behaviour/{spill,scratch} strategy/{scratch,spill} flows/{previous,revised}
ln -s ../sd-history-rebuild-980113-payment-combined previous
ln -s ../sd-history-rebuild-980113-journal-either baseline
ln -s ../sd-history-rebuild-980113/cash cash
for name in evidence order R0; do ln -s "previous/$name" "$name"; done
for file in BTC BTC-events; do ln -s "../previous/ledger/$file.parquet" "ledger/$file.parquet"; done
sha256sum --quiet -c code.sha256
for job in screen rivals attribution ledger events unresolved; do bash src/execute.sh "$job"; done
```

Follow strategy/README.md to build the native scanner, reconstruct both reference histories, check the alternate ledger and compute the candidate streaks. Run the two raise checks and the all-order analysis from the run root.

```bash
for chain in BTC BCH; do
    bash src/execute.sh "${chain}raise_input"
    bash raises/run.sh "$chain"
    bash src/execute.sh "${chain}raises"
done
bash src/bounds.sh
bash src/execute.sh sensitivity
bash src/execute.sh verify_release
bash strategy/raised.sh
```

The last command needs a fresh sibling directory named `raised-streaks`. It selects the complete streaks used for Tables 7 to 11 and Figures 5 and 6. It reuses the C++ raise classifications and recomputes trajectories and payments with DuckDB. The original run directory retains the candidate streaks for the selection audit. Use both figure PDFs under `../raised-streaks/strategy/figures/` for the paper. The packaging script stages the selected aggregates in `../raised-streaks/review/` alongside the candidate audits, then builds the review ZIP.

Run the commands in behaviour/README.md and behaviour/population/README.md to compute both scenarios, followed by bash src/execute.sh multi from the run root. Follow flows/README.md for the payment checks, first spends, allocation bounds and Figure 4. Use bash src/package.sh to verify the run and regenerate the manifests. The alternative uses identical main detector inputs and identical known flow inputs. The variant checks test this explicitly. Do not run unused diagnostic src/secondary.sql or strategy/variants.sql in place of unresolved and variant_members.

## Implementation and checks

DuckDB uses two threads and a 4 GB database limit per journal stage. Native stages share the heavy-job lock. OpenMP schedules unequal histories independently on the eight virtual CPUs. Preserve the existing numerical settings, member search limits and baseline order graph. The corrected BCH reachability join matches source and destination by transaction token in separate passes. The original actor join used excessive scratch and was stopped. The replacement inputs took about six seconds. The projected payment scan took about 98 seconds.

Read logs/verify_release.log and logs/multi.log for the final cross-checks. The original bounds wrapper has two historical failures. The interrupted join left bounds-original.exit at 143. The next attempt reached the summary but checked the scanner's root globally. A root is unique within player and rule. The corrected summary passed using those keys and the exact set check then passed independently. See logs/bounds_summary.exit and logs/verify_release.exit. The separate strategy and flow notes describe earlier diagnostics. These logs are retained for review.

The 63-step mask and million-state cap apply to the residual raise search after simple proofs. We test every permitted order of the member set subject to the progression and internal dependencies until a conflicting answer is found or the search completes or reaches its limit. Outside boundary constraints could rule out a conflicting order. Hence a failed proof only means unresolved. The alternative BCH treatment leaves the ten affected deposits as barriers. Ordinary results use net, settlement transfers use cash_net, and observed_net captures the additional transfers. See payments/additional.parquet for the payment dates and amounts.

The results manifest covers the aggregate review. The private manifest covers the four revised BCH ledger and event files, linked BTC inputs, payment selection, checked memberships, raise labels, response files, key binaries and the four revised figures. These hashes identify this run. Rebuilt binaries or Parquet files may differ in metadata or row order. Compare numerical aggregates and rerun the substantive tests as well.
