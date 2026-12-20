# Journal section 5.3, loss chasing

Each eligible single bet defines a possible comparison with the next transaction in the player's reference order. Multiple bets in that transaction remain simultaneous.

## Reproduction

From behaviour/ on Satoshi, after verifying the ledger and strategy/{chain}-order.parquet, run the following in sequence in a fresh branch with the same relative paths. The launch script acquires the shared heavy lock. Preserve earlier results before a rerun.

```sh
bash launch.sh bash -c 'bash build.sh && bash base.sh' >base.log 2>&1
bash launch.sh bash full.sh BTC >BTC.log 2>&1
bash launch.sh bash full.sh BCH >BCH.log 2>&1
bash launch.sh bash full.sh BCH-unresolved >BCH-unresolved.log 2>&1
bash launch.sh ../../../py/bin/python -B run.py BCH sensitivity >sensitivity.log 2>&1
```

The previous/ link points to the payment-combined run. build.sh inherits its DuckDB settings except for the journal limits of two threads and 4 GB. The native estimator reuses previous/src/model.cpp and model.hpp directly. Logs include wall time and maximum resident memory for the work stages. The fixed-effects transformation handles rows in actor and stratum order. No nested worker pools.

## Inputs and assumptions

* A record is a betting output. The immediate response has one observation per eligible preceding single-output wagering transaction with known stake and outcome. Order all candidate transactions by player, block height and the shared minimum-eligible-position rank. Omit rejected outputs. A transaction with uncertain acceptance stays in sequence. A multi-output wager cannot produce reactions between siblings.
* As in the previous single-wager analysis, an unclassified preceding outcome, stake or acceptance, or a preceding multi-output transaction, interrupts an outcome run. Position 3 includes all positions from 3 onward. Use only preceding accepted net results as the model covariate. An accepted but unpriced net result makes that covariate missing at all subsequent transactions. Activity with unresolved acceptance is outside the accepted net total.
* Continued play is established by any later verified wager, including another verified sibling set. An empty remaining candidate sequence gives no later observed bet. Remaining uncertain candidates alone leave follow-up unresolved. This distinguishes the absence of later activity from an unobservable immediate stake.
* The lowest non-rejected betting output index in the next transaction supplies the individual stake if the output is verified and its stake is known. A prior uncertain output blocks selection. Later uncertain siblings leave the known first output intact. Stake ties count as no increase. Each eligible preceding bet contributes at most one comparison.
* Game IDs in the BCH diagnostic are operator-assigned identifiers. The order comparison requires all candidates verified, known stakes, and complete distinct IDs. Report payment-only cases separately where that check is unavailable. The comparison measures consistency with an operator index, without dating player decisions.
* A player's rates require at least five eligible comparisons after each outcome. Each eligible player has equal weight in the two averages. The adjustment uses all eligible comparisons with a known prior cumulative net result, irrespective of the five-comparison criterion. It retains log stake, outcome and its position, identity by address by rule fixed effects, and 95% Student intervals clustered by identity.
* The settlement evidence diagnostic joins the next wager's actual funding inputs. BTC requires a referenced output to the recorded recipient. BCH requires the attributed payment output. A zero-payment BCH settlement may have a settlement block but no recipient output. These counts leave the samples unchanged. Confirmation timing cannot establish when a player learned the outcome.

## Robustness

The BCH-unresolved sample uses the same reference rank and the alternative payment ledger for the ten off-schedule receipts. Verify that differences in immediate comparisons, continuation, before_sats and adjusted support reconcile to BCH-sensitivity.csv. This is separate from changing the heuristic used to select the first stake within a transaction.

## Checks and reporting

* Verify and reconcile all inputs against the shared reference order in actions.sql. The first-winner payout tracing uses the previous/src/reuse-{chain}.sql script with file paths redirected only. The first win must be at the first candidate action and that action must be a single wager.
* Verify previous model coefficients, standard errors and interval endpoints against the saved reports. Compare the earlier and revised histories and report every added or lost comparison in comparison.csv. Check that the BTC history only gained comparisons at multi-output successors.
* Use next.csv for outcome-specific counts and rates. In particular known_followup is the denominator of no_later_pct. next_stake is the count of usable immediate stake comparisons. Use players.csv for equal-weighted player rates. model_support.csv reports the adjusted sample size. contrasts.csv reports the L1-W1 estimate in percentage points. The payment reuse row uses cohort repeat in {chain}-first-reuse.csv. All remaining files are checks and private intermediates.
* No sign or causal interpretation follows from a positive difference alone. All rates describe the selected on-chain histories during the fixed study window.
