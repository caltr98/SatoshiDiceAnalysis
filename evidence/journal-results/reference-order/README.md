# SatoshiDice journal analysis

The [results report](results/README.md) compares the two BCH payment treatments and reports how excluding bets shared with Flat Betting changes the results for Martingale and D'Alembert. We identify 2,444,455 streaks among 10,729,243 bets when we count the ten off-schedule receipts as wins. Leaving those deposits unresolved gives 10,729,233 bets and the same main strategy results.

| Question | Results | Code |
| --- | --- | --- |
| Which payments can be attributed to each bet? | [Reconstruction](../../payment-classification/table2.csv), [changes](results/flows/revised/BCH_ledger_bridge.csv) | [Payment evidence](code/src/attribution.sql), [ledger](code/src/ledger.sql) |
| How did players respond to a loss? | [BTC](results/behaviour/BTC/), [BCH](results/behaviour/BCH/), [BCH alternative](results/behaviour/BCH-unresolved/) | [Next transaction and estimation](code/behaviour/) |
| Which streaks satisfy each strategy? | [Main and parallel results](results/strategy/), [checks](results/qa/) | [Ordering and strategy detection](code/strategy/), [Martingale raise indicator](code/raises/check.cpp) |
| How did D'Alembert streaks fare when the player raised the stake after a loss? | [BTC](results/qa/BTC-dalembert-raises.csv), [BCH](results/qa/BCH-dalembert-raises.csv) | [Whole streaks in Table 10](code/strategy/dalembert_raises.sql) |
| What remains after excluding bets shared with Flat Betting? | [BTC](results/strategy/BTC-flat-overlap.csv), [BCH](results/strategy/BCH-flat-overlap.csv) | [Bet-level exclusion and cross-check](code/strategy/flat_overlap.sql) |
| Earlier ordering sensitivity checks | [BTC](results/qa/BTC-invariant-gain.csv), [BCH](results/qa/BCH-invariant-gain.csv) | [Membership and bankroll](code/src/bounds.sh), [comparison](code/src/sensitivity.sql) |
| Where did stakes and payouts go? | [Figure 4](../../wager-flows/), [bounds](results/flows/revised/bounds.csv) | [Allocation queries and checks](code/flows/) |

The [other revised figures](figures/) cover win rates, strategy comparisons and bankroll requirements. The figures and tables count the same bet in each strategy it satisfies. The separate parallel analysis removes exact duplicates within a strategy.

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

The [public verification query](verify.sql) compares the reconstruction, population, strategy, raise and flow totals across the published CSV files. The [full procedure](code/REPRODUCE.md) also uses the private ledgers, transaction extracts, earlier order graph and address clusters. Those files contain individual histories and are excluded from this release.

## Source layout

The [code](code/) directory follows the working directory of the revised analysis. The [dependencies](dependencies/) directory supplies the project sources used through the previous and baseline links in that working directory. These include the native scanner, fixed-effects estimator and both order solvers. For a build from source, make these directories available as code/previous and code/baseline in a fresh working copy, with the corresponding private inputs if running the full analysis. The executables use C++17, OpenMP and the DuckDB C API. Supply the matching duckdb.h on the include path. The launch scripts use the Linux Python 3.11 and DuckDB library paths of the study environment.

The public code and dependency manifests cover this Git version. The results manifest covers the report and the aggregate CSV files in this version. Historical diagnostics and setup instructions in the component directories document intermediate runs.
