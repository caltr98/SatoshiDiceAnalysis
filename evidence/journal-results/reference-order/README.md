# SatoshiDice journal analysis

The [results report](results/README.md) covers 1,175,458 streaks among 10,729,243 bets. All three strategies follow the player across betting addresses. Stakes and multipliers must agree within each step, but multipliers can change between steps. We retain 821,228 Flat Betting streaks, 158,754 Martingale streaks and 195,476 D'Alembert streaks. Both progressions require a verified increase in the stake per bet immediately after a loss. Returns, bankroll and profit targets include every step from the opening bet. Leaving the ten off-schedule BCH receipts unresolved gives 10,729,233 bets and the same main strategy results.

| Question | Results | Code |
| --- | --- | --- |
| Which payments can be attributed to each bet? | [Reconstruction](../../payment-classification/table2.csv), [changes](results/flows/revised/BCH_ledger_bridge.csv) | [Payment evidence](code/src/attribution.sql), [ledger](code/src/ledger.sql) |
| How did players respond to a loss? | [BTC](results/behaviour/BTC/), [BCH](results/behaviour/BCH/), [BCH alternative](results/behaviour/BCH-unresolved/) | [Next transaction and estimation](code/behaviour/) |
| Which streaks satisfy each strategy? | [Main results](results/strategy/), [checks](results/qa/) | [Player-wide analysis](code/player-wide/), [Raise checks](code/player-wide/check.cpp) |
| How often did the multiplier change within a streak? | [BTC](results/qa/BTC-switches.csv), [BCH](results/qa/BCH-switches.csv) | [Rules](code/player-wide/variable.hpp), [detection](code/player-wide/variable.cpp) |
| Which candidates included a raise after a loss? | [BTC](results/strategy/BTC-selection.csv), [BCH](results/strategy/BCH-selection.csv) | [Selection](code/player-wide/summarize.sql), [Outpoint replay](code/player-wide/replay.sql) |
| How often did players reach their profit targets? | [BTC](results/strategy/figures/BTC-endpoints.csv), [BCH](results/strategy/figures/BCH-endpoints.csv) | [First passage](code/strategy/profit.sql), [audit](code/player-wide/reconcile.sql) |
| What remains after excluding bets shared with Flat Betting? | [BTC](results/strategy/BTC-flat-overlap.csv), [BCH](results/strategy/BCH-flat-overlap.csv) | [Bet-level exclusion and cross-check](code/player-wide/flat_overlap.sql) |
| How do other orders and separate address histories affect the results? | [BTC](results/strategy/BTC-sensitivity.csv), [BCH](results/strategy/BCH-sensitivity.csv) | [Scenario analysis](code/player-wide/run.sh) |
| Where did stakes and payouts go? | [Figure 4](../../wager-flows/), [bounds](results/flows/revised/bounds.csv) | [Allocation queries and checks](code/flows/) |

The [other revised figures](figures/) cover win rates, strategy comparisons and bankroll requirements. The figures and tables count the same bet in each strategy it satisfies. We compare the reference order with two other admissible orders and with separate betting histories by address. The [historical diagnostics](results/historical/) describe the earlier candidate-based analysis.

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

## Source layout

The [code](code/) directory follows the working directory of the revised analysis. The [dependencies](dependencies/) directory supplies the project sources used through the previous and baseline links in that working directory. These include the native scanner, fixed-effects estimator and both order solvers. For a build from source, make these directories available as code/previous and code/baseline in a fresh working copy, with the corresponding private inputs if running the full analysis. The executables use C++17, OpenMP and the DuckDB C API. Supply the matching duckdb.h on the include path. The launch scripts use the Linux Python 3.11 and DuckDB library paths of the study environment.

The public code and dependency manifests cover this Git version. The results manifest covers the report and the aggregate CSV files in this version. Historical diagnostics and setup instructions in the component directories document intermediate runs.
