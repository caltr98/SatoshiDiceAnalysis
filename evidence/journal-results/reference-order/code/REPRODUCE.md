# Reproducing the journal analysis on Satoshi

This is an incremental analysis against the frozen private inputs. The source archive includes the changed stages, launchers, plotters and checks. It requires the existing Python environment, prior sources, binaries and chain extracts. Keep individual records and logs private. The review ZIP contains aggregate tables only.

## Current release

The main specification matches individual betting outputs in each player's reference transaction order. The original matcher prefers the same address, then the smallest sum of relative stake errors, then output position. The transaction-level detector and its address comparison remain benchmarks. A player can have several individual progressions at the same time. The capital required by one matched progression concerns that progression alone.

For a public check, run the top-level `verify.sql` from the directory above `code` in DuckDB. To rebuild the individual aggregate comparisons from the supplied CSVs alone, work on a copy of the release and run the following from the directory above `code`. Each command writes the combined tables into its own results directory.

```bash
for method in matching matching-variants; do
    mkdir "check-$method"
    cp -R "code/$method" "check-$method/code"
    cp -R "results/$method" "check-$method/results"
    (cd "check-$method" && python code/compare.py)
done
```

For the private rebuild use fresh sibling directories under the existing Satoshi validation directory. Set `src` to the absolute path of this extracted code directory. The transaction-level build named `variable-multiplier` must exist first. Follow the benchmark instructions below to regenerate it. Keep the existing ledger, order graphs, grid, native headers and the required Python environment available.

```bash
set -euo pipefail
umask 077
(cd "$src" && sha256sum --quiet -c code.sha256)
mkdir bet-matching bet-matching-variants journal-matching
cp -R "$src/matching" bet-matching/code
cp -R "$src/matching-variants" bet-matching-variants/code
cp -R "$src/journal-matching" journal-matching/code
(cd bet-matching && bash code/run.sh)
(cd bet-matching-variants && bash code/run.sh)
(
    cd journal-matching
    ln -s ../bet-matching matching
    ln -s matching/ledger ledger
    ln -s matching/baseline baseline
    bash code/journal.sh
)
```

The first job computes the reference and both alternative orders. The second keeps those orders and varies the matching rule. The third reads the original reference memberships and checks the published payments at individual outpoints. It computes the gain on opening and later bets, finishes, profit targets, overlap with Flat Betting at the output level, and within-streak multiplier changes. Figure 3 and the supplementary distribution plots use the same matched histories. Compare the outputs in the first two jobs' `results` directories with `results/matching` and `results/matching-variants`, respectively. Compare the third job's summary CSVs under `code` and `code/figures` with `results/individual`. Intermediate outpoint records stay on Satoshi.

The scripts retain two DuckDB threads, a 4 GB DuckDB memory limit and eight OpenMP workers. GNU C++17 and Boost.Multiprecision are required. The stand-alone exhaustive tests are `matching/test.cpp` and `matching-variants/test.cpp`. SHA-256 priorities for the hash variant use the lowercase transaction ID and the two side labels as specified in `matching-variants/priorities.sql`. The two sides of a single match represent different transactions. The implementation never infers an execution order for simultaneous bets.

## Transaction and address benchmarks

This earlier analysis uses one sequence of transaction steps per player and blockchain for all three strategies. The source of the transaction histories is the private candidate build described below. Keep that directory unchanged. If it already exists, start here from a fresh sibling directory named `variable-multiplier` under `validation` and extract the contents of this code directory into it. These paths assume the existing Satoshi environment.

```bash
set -euo pipefail
umask 077
sha256sum --quiet -c code.sha256
ln -s ../sd-history-rebuild-980113-game-records candidate
for name in ledger baseline previous; do ln -s "candidate/$name" "$name"; done
bash player-wide/run.sh
bash player-wide/export.sh
```

The runner compiles the C++ scanner and raise classifier in `player-wide` and uses DuckDB to build histories, check membership and price individual bets. The reference and address comparisons reuse the candidate transaction ranks. The other two runs use the same transitive spending paths, including intermediate transactions. At each choice, the latest eligible block position or the smallest SHA-256 digest of the displayed lowercase transaction ID (ASCII) determines which transaction comes next. Block position breaks equal digest ties. Each scenario redetects streaks and certifies raises independently. For the reported run we reused the two orders and their audits from the preceding player-wide analysis. The runner also supports a fresh build by regenerating both from the same inputs.

The scanner allows changes in multiplier between transactions under all three rules. See [the definitions](strategy/README.md) for the stake formulas. We check the observed increase after a loss separately for Martingale and D'Alembert. The classifier codes are 1 for a fixed answer from stakes, outcomes or block heights, 2 for an analytical proof using the multipliers, 3 for agreement after search, 4 for conflicting answers and 5 for an incomplete search. Codes 4 and 5 are unresolved. The order used to measure cash flows is unchanged by the classification. The scenarios are separate populations. Never add their totals together.

For the two ordering checks, `alter.py` verifies every dependency and the choice among eligible transactions. `player-wide/verify.sql` tests every potential join between adjacent steps, including steps outside a streak. `address.sql` compares Flat Betting with the earlier results for address histories where the multiplier never changed. `check.sql` counts steps whose multiplier differs from the opening multiplier and checks the exact stake bands. `reconcile.sql` checks the timing and required capital for each first passage independently. `replay.sql` independently recomputes counts, amounts, profitable endings and the opening-stake target from the ledger for all 24 rows. `ambiguity.sql` compares two counts of player-blocks with multiple admissible orders on BTC. The main figures use 34 targets per strategy and chain. The sensitivity table reports the one-opening-stake target with sufficient capital.

The aggregate overlay in `overlay.tar.gz` contains 37 CSV and PDF files and their checksum list. Its results replace the corresponding files in this release. The other tables, including the input eligibility categories, are unchanged upstream audits. The category for mixed or unknown outcomes can enter Flat Betting when stakes, multipliers and payments meet its requirements. The published `results/historical` directory identifies earlier diagnostics that concern different populations. The earlier benchmark plots are superseded by the individual matching plots. Run the public `verify.sql` from the directory above `code` against the complete aggregate release.

## Rebuilding the private candidate inputs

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

The final command reproduces the earlier `raised-streaks` review, which used separate address histories for Flat Betting. The current player-wide run relies on the candidate files before this selection step. The earlier review is unnecessary when those inputs already exist.

Run the commands in behaviour/README.md and behaviour/population/README.md to compute both scenarios, followed by bash src/execute.sh multi from the run root. Follow flows/README.md for the payment checks, first spends, allocation bounds and Figure 1. The earlier src/package.sh covers the historical review only. The alternative uses identical main detector inputs and identical known flow inputs. The variant checks test this explicitly. Do not run unused diagnostic src/secondary.sql or strategy/variants.sql in place of unresolved and variant_members.

## Implementation and checks

DuckDB uses two threads and a 4 GB database limit per journal stage. Native stages share the heavy-job lock. OpenMP schedules unequal histories independently on the eight virtual CPUs. Preserve the existing numerical settings, member search limits and baseline order graph. The corrected BCH reachability join matches source and destination by transaction token in separate passes. The original actor join used excessive scratch and was stopped. The replacement inputs took about six seconds. The projected payment scan took about 98 seconds.

Read logs/verify_release.log and logs/multi.log for the final cross-checks. The original bounds wrapper has two historical failures. The interrupted join left bounds-original.exit at 143. The next attempt reached the summary but checked the scanner's root globally. A root is unique within player and rule. The corrected summary passed using those keys and the exact set check then passed independently. See logs/bounds_summary.exit and logs/verify_release.exit. The separate strategy and flow notes describe earlier diagnostics. These logs are retained for review.

The 63-step mask and million-state cap apply to the residual raise search after simple proofs. We test every permitted order of the member set subject to the progression and internal dependencies until a conflicting answer is found or the search completes or reaches its limit. Outside boundary constraints could rule out a conflicting order. Hence a failed proof only means unresolved. The alternative BCH treatment leaves the ten affected deposits as barriers. Ordinary results use net, settlement transfers use cash_net, and observed_net captures the additional transfers. See payments/additional.parquet for the payment dates and amounts.

The results manifest covers the aggregate review. The private manifest covers the four revised BCH ledger and event files, linked BTC inputs, payment selection, checked memberships, raise labels, response files, key binaries and the four revised figures. These hashes identify this run. Rebuilt binaries or Parquet files may differ in metadata or row order. Compare numerical aggregates and rerun the substantive tests as well.
