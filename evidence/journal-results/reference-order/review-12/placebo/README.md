# Outcome permutations

We ask how many sequences would satisfy each progression if the outcomes could exchange places among comparable bets. We keep the observed stakes, betting addresses, odds, transaction order and candidate payments' availability fixed. The resulting count measures compatibility with each progression under this particular permutation. It cannot establish how many players intended to follow it.

## What changes

For each blockchain and player cluster, we group outputs by betting address, the ledger's rule period (`era`), win probability bounds and exact payout multiplier. Within each group we permute wins and losses without replacement. We always begin with the observed outcomes. The group boundaries use the available history, so a sequence can receive an outcome observed later. This is a retrospective comparison. If a player's stakes or decision to continue depended on earlier outcomes, that dependence can remain in the observed pattern of stakes even after permutation.

The [operator's announcement](https://bitcointalk.org/index.php?topic=77870.msg1431284#msg1431284) places the change in Bitcoin's draw rule at 00:00 GMT on 3 January 2013. Before that date the bets in one transaction shared a draw. We exchange their outcome vectors together, and only between transactions with the same ordered list of address and rule combinations among the included bets. We retain the recorded output positions for this alignment. We separate these transactions from those under the later rule. The shared-draw check tests whether a losing threshold could exceed or equal a winning threshold in the same vector. The BTC data contain no such conflicts among the included bets, so this check excludes no groups.

We leave singleton groups and groups containing identical outcome vectors unchanged. Consequently the placebo includes the patterns that arise in these groups. Unknown outcomes and incomplete payments keep their original status. When a payment is unknown we cannot assign a hypothetical return to it, so we exclude the bet from the permutation pool. A candidate containing an unknown payment still fails the original completeness criterion. The BTC and BCH group reports count players represented in the matching input, which requires a known positive stake and multiplier.

## From each draw to the counts

The control (seed 0) uses the observed outcomes. For each of seeds 1 through 99 we initialise a separate `std::mt19937_64` stream for each chain. We process players by their reference integer identifier and group signatures in lexicographic order. We use Fisher–Yates shuffling with rejection of the lower remainder to draw each index uniformly. Each run checks that every group retains its original number of wins.

We repeat the original individual matching procedure separately for Martingale (rule 2) and D'Alembert (rule 3). We check the eligibility of each raise under alternative admissible orders of the matched bets, including the original search limits. A retained streak must contain an increase after a loss and have known payments throughout. The original payouts serve only to check completeness. Because the observed payouts would be inconsistent with permuted outcomes, the exercise reports counts only.

For each progression and blockchain, `summary.csv` gives the observed count alongside the extrema, median and central 95% of the 99 permutation counts. The endpoints use DuckDB's interpolated sample quantiles at 0.025 and 0.975. These intervals describe variation between permutations for the fixed histories. They do not measure population sampling uncertainty or identify a causal effect.

## Verification

Run the following command from this directory in the published tree. It checks the partition of candidates, the number of trials, the group totals, the shared draws and the unpermuted replay against the reference CSVs. It then regenerates `summary.csv`.

```bash
python -c "import duckdb; print(duckdb.sql(open('summary.sql').read()).fetchall())"
```

The `*-counts.csv` files contain one row per seed and rule for each chain. The columns count candidates, candidates missing payments, candidates with no qualifying raise, unresolved cases, retained streaks, bets and players in retained streaks. Each `*-groups.csv` file shows how many players and groups have no permutable variation. Mutable bets belong to groups with at least two distinct vectors. Any individual bet in such a group may receive its original outcome in a permutation. The `*-shared.csv` files cover multi-bet transactions with a shared draw. Empty sums for BCH indicate that the historical BTC draw rule did not apply.

## Regenerating counts from private inputs

The commands below use the original Satoshi layout in the [reproduction guide](../../code/REPRODUCE.md). They require a completed reference scan in `validation/bet-matching`, including the reference inputs, individual ledger and original ordering graph. Copy the source files here into a fresh private `validation/review-12/placebo` and run the following commands there. Intermediate files contain individual histories and must remain private.

```bash
set -e
umask 077
for chain in BCH BTC; do
    flock ../../heavy.lock ../../../py/bin/python export.py "$chain"
done
bash run.sh
```

The build imports the [matching](../../code/matching/match.hpp) and [certification](../../code/matching/check.cpp) routines directly. It skips ambiguity diagnostics calculated after the matching decision, simplifies addition of zero rational costs and uses exact state equality in an open-addressing table during certification. When a transaction boundary's predecessor outcomes, opening indices and applicable progression levels recur, the matching costs and eligible links remain unchanged. The program can therefore reuse those links. It can also reuse search-limit results for identical sequences of signed bet indices under the same rule. All checks use the same reference graph and frozen set of usable bets. The shared process lock is released after each permutation.
