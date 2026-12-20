# Journal results

The [current analysis](reference-order/) uses 10,729,243 bets. All bets in a step have the same multiplier, which may change between steps. Its [results and checks](reference-order/results/) cover both treatments of ten off-schedule receipts, the reference order across all of a player's addresses, two other admissible orders and a separate analysis by betting address. See the [reconstruction table](../payment-classification/table2.csv) for the corresponding payment counts.

## Earlier combined history

The remaining directories and top-level CSV files here describe the earlier analysis of 6,356,403 BTC and 4,371,467 BCH wagers. They remain available to reproduce the earlier comparisons.

## Reading the tables

* R2 contains population statistics and Flat Betting repetitions by chain. The all rows include both single-output and multiple-output wagers.
* The history tables and the response counts in qa describe consecutive wagers. The archive comparison uses its own observation period.
* The inclusive directory covers individually placed wagers in the reference order. Flat denotes Flat Betting, M denotes Martingale and D denotes D'Alembert. The tolerance is 5% for Flat and M and 15% for D. Each strategy includes every matching wager. The tolerance sweep reports returns in percent.
* The fixed tables cover streaks with the same wagers in every admissible order. Win rates use known outcomes. Monetary totals use streaks with known payments throughout. The first, later and uncertain-first columns partition the net result. The overlap table measures the contribution of shared wagers to both Flat and M.
* The order directory contains the counts and bounds used in the earlier draft. Select the compatible cohort for individual strategies. Use the union row for distinct wagers across strategies.

A wager can belong to several strategies. Adding their counts or net results would count shared wagers more than once. Rates are fractions unless a column specifies percentages. The estimates use unrounded amounts, so rounded components can differ from their displayed total.

These files contain aggregate results. Reconstructing the wager histories and enumerating the admissible orders requires the private ledgers.
