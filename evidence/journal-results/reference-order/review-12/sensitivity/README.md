# Sensitivity to BCH payment evidence

These two checks change the BCH inputs independently. Both reuse the reference transaction ranks, matching priorities, 5% tolerance, rule-specific raise certification and accounting in [the main analysis](../../README.md). Rule 1 denotes Flat Betting, 2 Martingale and 3 D'Alembert.

## Which outcomes enter the detector?

* **without_recovered** withholds all 14,507 additional scheduled wins inferred from a payment in a transaction containing multiple betting outputs without an operator record for that output. The ten above-deposit payments at unknown stakes were already ineligible. A verified sibling can still participate.
* **censored** withholds single-output, unrecorded, chain-inferred losses when the observation window closes before the bet has had the longest observed verified payout delay to settle. This extreme stress test uses the maximum across the entire BCH ledger of payout height less bet height among wins with a positive ordinary prize, a named transaction and an assigned payment output through height 980,113. The lag was 124,313 blocks. A claim without a payment output cannot set that lag. It includes the unusually late treasury matches accepted under the reference rules. The horizon uses hindsight. It does not estimate a typical payment delay or the number of hidden wins.

The tests leave the original ledger unchanged. Each removed output becomes ineligible for all three detectors. When every bet in a transaction is withheld, a gap in its player's original transaction ranks prevents matching across it. Each test rematches every eligible player from scratch, permits new streaks and recomputes all 34 target rows per rule. The procedures do not assign an alternative outcome to any missing bet.

## Main results

| BCH inputs | Martingale streaks | Return | Reached target | D'Alembert streaks | Return | Reached target |
|---|---:|---:|---:|---:|---:|---:|
| Reference | 13,561 | −15.04% | 38.24% | 25,451 | −22.01% | 23.33% |
| Withhold recovered wins | 13,561 | −15.04% | 38.24% | 25,451 | −22.01% | 23.33% |
| Censor late losses | 13,164 | −14.64% | 37.84% | 24,962 | −21.83% | 22.89% |

The target equals the opening stake, allowing sufficient capital. Withholding 14,507 wins affected 315 players overall. Just one retained Martingale streak and one retained D'Alembert streak contained such bets. Each was replaced by a different history. Flat Betting had 2,567 affected streaks, with aggregate profit falling from $9,799,989 to $9,746,107 after rematching.

Censoring 154,303 inferred losses from 147,759 players affected 402 Martingale and 491 D'Alembert streaks. Rematching added five Martingale and two D'Alembert histories. Neither test reversed the two progressions' ranking for return or for reaching the target with sufficient capital. These tests describe sensitivity to specific exclusions. They cannot establish the true outcomes of unrecorded games.

## Reading the results

[Comparison](results/comparison.csv) reports all three specifications, counting each strategy separately. The one-opening-stake target uses the published accepted-stake replay. The column `reached` allows enough funds and `at1` limits the bankroll to the opening stake. The `before_raise` column is a separate marginal count with sufficient capital, meaningful only for rules 2 and 3. Monetary sums use daily USD prices. Return percentages weight by turnover. Target percentages count each retained streak once.

Files ending in `-removed.csv` describe the withheld outpoints and players. Files ending in `-stability.csv` count directly exposed bets and streaks **in the original retained histories**. The stability check compares every ordered member within strategy and player. A history that changes length counts once as lost and once as new. A changed history need not have contained a withheld output, because the matcher can reassign other bets. Counts of exposed or changed players are distinct within each rule. The `-summary.csv` and `-targets.csv` files retain the reference transaction ordering label. The filename identifies the intervention.

## Verification

Run the following command in this directory of the release, with DuckDB installed.

```sh
python -c "import duckdb, pathlib; print(duckdb.sql(pathlib.Path('verify.sql').read_text()).fetchall())"
```

Rebuilding the histories requires private inputs from the [incremental procedure](../../code/REPRODUCE.md). Start with the completed `validation/bet-matching` run and its linked ledgers, ordering, baseline inputs and registered Python environment. Place this directory at `validation/review-12/sensitivity` on Satoshi and run `bash run.sh`. The script rebuilds both C++17 binaries from the original matching sources into its own directory. Each stage acquires the shared job lock. DuckDB runs with two threads and a 4 GB limit and OpenMP uses eight workers. Intermediate files contain individual histories and stay private.

The original matching checks validate links, order, stake bands, payments and eligibility. An independent replay uses affordable maximum gains at each bankroll to verify first crossings for all target rows. The comparison stage checks that no removed bet survived and that no player outside the affected population changed histories.
