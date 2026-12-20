# SatoshiDice journal analysis

The [results report](results/README.md) covers 10,729,243 bets. One transaction can place several simultaneous bets. We match individual bets across consecutive transactions of each player, following all the player's betting addresses. Each streak starts with one bet. Its multiplier may change between bets. For Martingale and D'Alembert we require a verified increase in the stake immediately after at least one loss. Returns and profit targets include the opening bet.

We retain 1,182,861 Flat Betting streaks, 183,908 Martingale streaks and 245,116 D'Alembert streaks. Each bet can count once per strategy. We compare four matching rules under three transaction orders and provide the earlier transaction and address analyses as benchmarks.

| Question | Results | Code |
| --- | --- | --- |
| Which payments can be attributed to each bet? | [Reconstruction](../../payment-classification/table2.csv), [changes](results/flows/revised/BCH_ledger_bridge.csv) | [Payment evidence](code/src/attribution.sql), [ledger](code/src/ledger.sql) |
| How did players respond to a loss? | [BTC](results/behaviour/BTC/), [BCH](results/behaviour/BCH/), [BCH alternative](results/behaviour/BCH-unresolved/) | [Next transaction and estimation](code/behaviour/) |
| Which streaks satisfy each strategy? | [Main results](results/individual/), [BTC candidates](results/matching/reference-BTC-summary.csv), [BCH candidates](results/matching/reference-BCH-summary.csv) | [Matching](code/matching/), [journal calculations](code/journal-matching/) |
| How often did the multiplier change within a streak? | [BTC](results/individual/BTC-switches.csv), [BCH](results/individual/BCH-switches.csv) | [Selection](code/journal-matching/select.sql) |
| How often did players reach their profit targets? | [BTC](results/individual/figures/BTC-endpoints.csv), [BCH](results/individual/figures/BCH-endpoints.csv) | [First passage](code/journal-matching/profit.sql) |
| What remains after excluding bets shared with Flat Betting? | [BTC](results/individual/BTC-flat-overlap.csv), [BCH](results/individual/BCH-flat-overlap.csv) | [Bet-level exclusion](code/journal-matching/flat_overlap.sql) |
| How do ordering and matching affect the findings? | [Comparisons](results/matching-variants/comparison.csv), [membership](results/matching-variants/membership.csv), [targets](results/matching-variants/targets.csv) | [Matching variants](code/matching-variants/) |
| What did the earlier transaction and address benchmarks show? | [BTC](results/strategy/BTC-sensitivity.csv), [BCH](results/strategy/BCH-sensitivity.csv), [earlier checks](results/qa/) | [Benchmark](code/player-wide/) |
| Where did stakes and payouts go? | [Figure 1](../../wager-flows/), [bounds](results/flows/revised/bounds.csv) | [Allocation queries and checks](code/flows/) |

The [other figures](figures/) cover win rates, strategy comparisons and bankroll requirements. The [historical diagnostics](results/historical/) describe earlier calculations.

## Checks using only public data

Run these commands from this directory. The SQL uses DuckDB 1.5.5. The allocation tests use the Python standard library. The figure uses Python 3.10 or later, NumPy and Matplotlib.

```sh
(cd results && sha256sum -c results.sha256)
(cd code && sha256sum -c code.sha256)
(cd dependencies && sha256sum -c dependencies.sha256)
(cd ../../payment-classification && duckdb :memory: < table2.sql)
duckdb :memory: < verify.sql
python code/flows/test_bounds.py
(cd ../../wager-flows && python build_wager_flows.py)
```

The [public verification query](verify.sql) compares the reconstruction, population, strategy, raise, sensitivity and flow totals across the published CSV files. The [full procedure](code/REPRODUCE.md) also uses the private ledgers, transaction extracts, earlier order graph and address clusters. Those files contain individual histories and are excluded from this release.

## Additional evidence

[Journal robustness checks](review-12/) contains the payment evidence audit, permutation results, player and timing sensitivities, and checks that reproduce the revised findings from aggregate data. The [public matching example](review-12/example/) compiles the original matcher. The [earlier payment stages](review-12/reconstruction/) document how the private ledger was classified.

## Source layout

The [code](code/) directory follows the working directory of the revised analysis. The [dependencies](dependencies/) directory supplies the project sources used through the previous and baseline links in that working directory. These include the native scanner, fixed-effects estimator and both order solvers. For a build from source, make these directories available as code/previous and code/baseline in a fresh working copy, with the corresponding private inputs if running the full analysis. The executables use C++17, OpenMP and the DuckDB C API. Supply the matching duckdb.h on the include path. The launch scripts use the Linux Python 3.11 and DuckDB library paths of the study environment.

The public code and dependency manifests cover this Git version. The results manifest covers the report and the aggregate CSV files in this version. Historical diagnostics and setup instructions in the component directories document intermediate runs.
