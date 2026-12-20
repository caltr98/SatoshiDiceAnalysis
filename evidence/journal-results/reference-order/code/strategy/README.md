# Earlier transaction and address benchmarks

The [main report](../README.md) describes the individual betting sequences derived with the [matching code](../matching/). See the [alternative rules](../matching-variants/) and [journal calculations](../journal-matching/) for the new comparisons and tables.

The following procedure documents the earlier benchmark in commit `2014a4c`.

For that benchmark, follow the [reproduction instructions](../REPRODUCE.md) through the [player-wide run](../player-wide/run.sh). We order each player's betting transactions on each chain by block height. Within a block we respect direct and indirect spending paths and repeatedly choose the eligible transaction listed first. A rejected bet is skipped. An uncertain acceptance interrupts the relevant history.

Each accepted output is a bet. All bets in a single transaction form one step. All bets within a step must have the same stake and multiplier. The multiplier can change between steps. Martingale and D'Alembert also require a common known outcome within the step. Flat Betting ignores the outcome. A step that fails a condition interrupts the affected strategy.

Let `b` and `m` be the observed stake per bet and payout multiplier at the previous step. Write `m_next` for the multiplier at the next step. The opening values are `b1` and `m1`.

* Flat Betting repeats `b`, irrespective of the next multiplier.
* Martingale resets the stake to `b1` after a win. After a loss the prescribed stake is `b × m / (m_next − 1)`.
* D'Alembert starts at level 1. After each loss the level rises by one, and after each win it falls by one with a minimum of 1. With the updated level `d`, the prescribed stake is `d × b1 × (m1 − 1) / (m_next − 1)`.

When the multiplier rises, the prescribed stake can fall even after a loss. We therefore check the actual stake increase separately for both progressions.

We apply the same selection to each analysis. Streaks have at least two steps, meet the 5% tolerance and have complete payments. We retain a Martingale or D'Alembert streak only when we can establish a strict increase in the stake per bet immediately after a loss. We follow the whole streak from its opening step, even when it reaches a profit target before the first raise.

In the two ordering checks we change only which eligible transaction comes next. One uses the latest eligible block position. The other gives priority to the smallest SHA-256 digest of the displayed transaction identifier. The third comparison keeps the reference order and follows each player's bets separately at each betting address. These are complete alternative analyses. Overlapping memberships should never be added across scenarios.

## Earlier runs with a constant multiplier

The following commands document the earlier candidate and selection stages. Use the corresponding sources at commit `42af6af` for that comparison. The old `strategy/raised.sh` used address-specific Flat Betting, and `src/package.sh` bundled the previous release. Run the player-wide benchmark after preparing the input histories. The historical diagnostics in `results/historical/` do not enter the benchmark sensitivity table.

Run from this directory on Satoshi after the corrected ledgers are available. The following commands assume a fresh output directory with source files, the existing previous and baseline links, and the same ledger and Python environment layout. Each stage acquires the shared lock. Builds use the journal-either scanner and independent audit directly. DuckDB runs two threads with a 4 GB limit. OpenMP uses eight workers for independent histories.

```bash
bash build.sh
bash run.sh BTC order nodes scan members profit compare payments flat_overlap dalembert_raises check
bash run.sh BCH order nodes scan members profit variant_members payments flat_overlap dalembert_raises check
```

The commands above produce candidates. Follow [the reproduction instructions](../REPRODUCE.md) for the native Martingale check. Then run `bash strategy/raised.sh` from the run root. [Selection](select_raised.sql) retains every step of a Martingale streak labelled Yes and every D'Alembert streak with a verified raise. It leaves Flat Betting and the supplementary address analysis unchanged. [The audit](audit_raised.sql) compares each retained streak and its first passage times with the original records. The sibling directory `raised-streaks/strategy/` preserves this earlier result for comparison.

To reproduce the D'Alembert candidate classifications from existing streaks and their bet records, run `bash run.sh BTC dalembert_raises` and `bash run.sh BCH dalembert_raises`. The [query](dalembert_raises.sql) assigns a streak to Yes if the stake per bet rose in the step immediately after at least one loss. It counts every bet in the streak, including bets shared with Flat Betting. A streak ends ahead when its net gain in satoshis is positive. We convert each bet at its price on the betting date and divide the group's total dollar gain by its total dollar stake to compute the return.

With a constant multiplier the earlier query could check the classification against the range of stakes in each streak. Until the first loss followed by another step, stakes stay within 5% of the opening stake. After that loss the target doubles, so the two ranges cannot overlap. That argument applied to the earlier constant-multiplier analysis only.

To reproduce the earlier address-specific Flat Betting overlap with the original payment and membership files, run `bash run.sh BTC flat_overlap` and `bash run.sh BCH flat_overlap` on their own. The [query](flat_overlap.sql) splits each progression by membership in a complete Flat Betting streak on the same chain. It checks the unrounded totals against whole streaks, then independently recovers the remaining outputs from player and address step identifiers. The original `*-overlap.csv` files retain the Martingale comparison. The `*-flat-overlap.csv` files cover both progressions.

The optional launch helper complete.sh records the exact sequence used to finish this run after the BTC replay audit. It waits for the two BCH ledger exit markers. It is not needed for a clean reproduction. The compare step only applies to BTC because its prior invariant solver used the same ledger. A separate BCH solver handles the corrected ledger.

The earlier analysis grouped Flat Betting by address and Martingale and D'Alembert by player. Its parallel diagnostic also projected Martingale and D'Alembert by address. It only counts a streak if at least one step included executed bets at two or more addresses. It excludes exact duplicates of the same strategy in the primary population, using matched transactions with identical output counts. Each address is a subset of its transaction, so equality of counts at every step proves equality of outpoints. The two populations are separate and may share some bets. The audit also shows transactions with uncertain simultaneous participation.

## Reading the results

The sequence file joins the ledger by actor, h and pos for barrier events. Sort by h and seq. The member key is chain, rule and whole_key within each analysis. Rule 1 denotes Flat Betting, 2 Martingale and 3 D'Alembert. The first step token identifies whole_key. The token is the lowest event ID in a step. Each member has a 1-based position within its streak and the reference rank arank within its player's history. The sequence number seq is projected by address where appropriate. The outpoints file maps the retained members to ledger IDs. A positive gaps count removes the whole streak from the common strategy population.

Use kept.parquet and the summary CSVs prefixed by chain for financial results. Stakes and gains are integer satoshis. The capital required to place step i equals its total stake less all gains up to i minus one. The maximum over the prefix is the starting bankroll needed for that prefix. Net gain strictly above zero defines the first profit. Positive targets use the prior 12-decimal grid applied to the entire opening stake. The hits file reports the first qualifying step and the required starting capital through that step. The curves file repeats the same reference count in both endpoints for compatibility with the earlier plotter. Its counts do not represent bounds. The raised flag in kept is a reference-order diagnostic. Only the separate all-order raise check can classify the manuscript's Yes, No and Unresolved groups.

The raw node and member USD products are preliminary floating point fields from Parquet. For exact attribution the profit stage computes fresh 38-digit decimal products of the step amounts by the transaction-day price. Divide priced_net and priced_stake by 10^20 for USD. The payments stage verifies these amounts by summing the outpoints independently. It also checks the step count, amount staked, net gain, first positive step, raise and capital. For each strategy the benchmark [check](../player-wide/check.sql) independently verifies the progression inequalities and counts the steps whose multiplier differs from the opening multiplier. Diagnostic logs preserve earlier failed checks. See the final QA and bands CSVs for the corrected results.

## Earlier variant checks and audit history

The strict variants.sql diagnostic checked whether the alternative ledger would also preserve the simultaneous-address flag at every eligible step. It failed on three BCH address steps. Keep that test and its log. The separate variant_members.sql analysis traces those flags through the complete address-projected streaks. On the ten disputed wins, both ledgers interrupt the affected player and address streams. The earlier main analysis excluded 509 address-level Flat Betting streaks for missing payments. In the secondary projection one Martingale and one D'Alembert membership disappear when the ten wins become unresolved. Each has two bets, approximately USD 0.43 in turnover and USD 0.02 in net gain. Do not mix this sensitivity case into the main results.

The first BTC outpoint check used the minimum outcome across simultaneous bets in its independent replay. This disagreed with the detector on four Flat Betting raise diagnostics, with every financial metric and strategy membership unchanged. The replay now verifies a common outcome across all simultaneous bets before coding a loss. The strict comparison is unchanged.

## Figure inputs

The earlier benchmark figures use the baseline journal-either plotters with reference-order inputs. The distribution plot reads per-value counts without player IDs. The target plot uses the first qualifying step's required capital for each target. For each of the 204 chain, strategy and target combinations we compare the plot’s endpoint and the four labelled budgets against direct hit counts. Keep individual histories and sensitive artefacts on Satoshi.
