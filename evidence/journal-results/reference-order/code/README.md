# SatoshiDice journal analysis

The observation window ends at BTC block 478,558 and BCH block 980,113. The estimates describe the bets we could identify. The data do not establish the order of the player's decisions within a block or whether the player already knew an outcome when betting again.

## Two treatments of the ten deposits

The ten deposits totalled 0.0075 BCH. The players received 0.028095 BCH, or 0.020595 BCH above the amount sent. Each transfer exceeded its deposit but differed from the scheduled prize. The paper counts these as wins. The second computation leaves execution unresolved. Neither computation assigns an accepted stake or an ordinary prize to these ten deposits.

| Measure | Count as wins | Leave unresolved |
|---|---:|---:|
| BCH bets | 4,372,840 | 4,372,830 |
| Bets on both chains | 10,729,243 | 10,729,233 |
| BCH betting transactions | 1,797,765 | 1,797,764 |
| BCH wins | 1,076,369 | 1,076,359 |
| Multi-output BCH candidates with uncertain acceptance | 127,897 | 127,907 |
| BCH bets with known stake and result in money | 4,367,655 | 4,367,655 |
| BCH player net on those bets | −$2,404,036 | −$2,404,036 |
| Adjusted BCH comparisons | 837,784 | 837,895 |
| Adjusted difference after first loss versus first win, percentage points | 13.7199 | 13.7231 |

The estimates of flows are unchanged across the two treatments. In the main strategy analysis, a missing stake and an unresolved acceptance both interrupt a sequence. The ten deposits therefore have the same effect on streak identification in either treatment.

## Payment reconciliation

Across 4,504,944 BCH outpoints, 4,477,242 were outside the correction groups and their checked fields stayed unchanged. We withdrew 13,144 losses supported only by recomputed draws. That removes 52.07389662 BCH of stakes and the corresponding losses. Chain evidence identified 14,507 additional scheduled wins, including 919 with operator warnings. For 41 already recorded wins with payment questions we located 40 prizes. One payment remains unknown.

For the 26 games paid twice, the prize is the first payment at settlement. The second transfers total 1.38625 BCH and remain separate. The bridge in flows/revised/BCH_ledger_bridge.csv distinguishes ordinary net (delta_gain), net settlement (delta_settlement) and traced transfers including the later payments (delta_observed), all in satoshis. Supplementary population cash fields reflect settlement accounting. Do not use them as a total of all traced receipts.

The observed BCH win rate exceeds the expected rate by 0.107 percentage points (95% interval 0.037 to 0.178). When a record is missing, a payment can establish a win. Absence of a payment alone cannot establish a loss. This asymmetry can raise the measured win rate.

## Strategy results and order

For each player on each blockchain, we follow betting transactions across all addresses. We process blocks in increasing order of height. In each block, a transaction becomes eligible when we have placed all its direct and indirect predecessors. The reference order chooses the eligible transaction listed first in the block.

Of the 6,356,403 BTC bets, 4,517,927 (71.08%) occurred in blocks where the player's betting transactions admitted more than one order. We count every bet in such a group, including those with a fixed position. This percentage measures how often the order is ambiguous at the group level. It does not estimate how often a miner changed the order of the player's bets.

Each accepted output is a bet. All bets in one transaction form a step. We use the stake per bet to identify the strategy and the sum of stakes in a step to calculate the required bankroll. Stakes and multipliers must agree within a step. Martingale and D'Alembert also require the same known outcome for all bets in a step. Each streak has at least two consecutive steps, a constant multiplier and stakes within 5% of the amounts prescribed by its rule.

Across all three strategies we retain 1,115,733 streaks. We exclude 453 additional BCH Flat Betting streaks with incomplete payments. For Martingale and D'Alembert we also require at least one increase in the stake per bet immediately after a loss. If the raise cannot be established across admissible orders of the same streak, we leave the raise unresolved. The following counts partition the progression candidates.

| Chain | Strategy | Candidates | No raise | Unresolved | Retained |
| --- | --- | ---: | ---: | ---: | ---: |
| BTC | Martingale | 605,362 | 460,598 | 482 | 144,282 |
| BTC | D'Alembert | 601,819 | 421,643 | 0 | 180,176 |
| BCH | Martingale | 151,456 | 142,475 | 70 | 8,911 |
| BCH | D'Alembert | 144,954 | 133,588 | 0 | 11,366 |

The following results include every step of each retained streak. The profitable share uses gains in satoshis. Return equals 100 times the total net result divided by the total stake, both converted to USD at bet-date prices. Overlapping strategies count a shared bet once each.

| Chain | Strategy | Streaks | Finished ahead | Wagered (USD) | Player net (USD) | Return |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| BTC | Flat Betting | 611,106 | 47.21% | 25,356,663 | −1,040,743 | −4.10% |
| BTC | Martingale | 144,282 | 50.81% | 9,593,928 | −2,442,568 | −25.46% |
| BTC | D'Alembert | 180,176 | 41.88% | 8,936,673 | −2,721,595 | −30.45% |
| BCH | Flat Betting | 159,892 | 58.01% | 33,341,561 | 8,669,908 | 26.00% |
| BCH | Martingale | 8,911 | 50.43% | 1,417,146 | −216,057 | −15.25% |
| BCH | D'Alembert | 11,366 | 34.03% | 1,424,530 | −362,691 | −25.46% |

Players lost money both at the opening step and over the remaining steps under each progression on both chains. The payment tables give the breakdown in Table 9.

## Bankroll and profit targets

We start at the opening step, even when a profit precedes the first raise. The first two numeric columns count streaks that ever went ahead and the subset ending at that first profit. The last three count streaks reaching a profit equal to the opening stake with the indicated starting bankroll. Divide each count by the corresponding total in the preceding table to reproduce the shares of all retained streaks. Figure 6 uses the first crossing of each of the 34 targets, with immediately reusable payments.

| Chain | Strategy | Ever ahead | Ended at first profit | Target with 1× | Target with 10× | Target with sufficient funds |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| BTC | Flat Betting | 391,581 | 34,695 | 174,830 | 211,726 | 212,240 |
| BTC | Martingale | 88,472 | 42,645 | 12,530 | 56,411 | 58,284 |
| BTC | D'Alembert | 96,582 | 43,985 | 17,648 | 65,878 | 65,903 |
| BCH | Flat Betting | 131,302 | 3,326 | 81,258 | 85,778 | 85,866 |
| BCH | Martingale | 5,001 | 2,636 | 795 | 3,881 | 4,345 |
| BCH | D'Alembert | 4,872 | 2,579 | 1,235 | 4,086 | 4,164 |

A larger share of D'Alembert streaks reached this target with only the opening stake available. With sufficient funds a larger share of Martingale streaks reached it. This comparison describes the selected histories. Classification depends on subsequent play and cannot establish the effect of a raise.

## Supplementary comparison excluding bets shared with Flat Betting

For each retained progression we split individual bets by membership in a complete Flat Betting streak. We preserve the original streak boundaries. A bet that satisfies both progressions and falls outside Flat Betting remains in both rows for its chain.

| Chain | Strategy | Shared bets | Shared net (USD) | Remaining bets | Remaining stake (USD) | Remaining net (USD) | Remaining return |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BTC | Martingale | 170,636 | −313,708 | 311,082 | 8,164,036 | −2,128,861 | −26.08% |
| BTC | D'Alembert | 174,486 | −325,326 | 314,612 | 7,430,040 | −2,396,269 | −32.25% |
| BCH | Martingale | 12,280 | −6,494 | 21,221 | 1,193,878 | −209,563 | −17.55% |
| BCH | D'Alembert | 9,759 | −7,931 | 20,658 | 1,161,117 | −354,760 | −30.55% |

In strategy/BTC-flat-overlap.csv and strategy/BCH-flat-overlap.csv, rule 2 denotes Martingale and rule 3 denotes D'Alembert. Rows with shared_flat=false give the remaining bets. Return is 100 times the net result divided by the amount wagered on those bets. The analysis uses unrounded USD amounts at bet-date prices. Rounding each reported amount separately can produce a one-dollar difference in the sum.

## Candidate checks

The files `qa/BTC-dalembert-raises.csv` and `qa/BCH-dalembert-raises.csv` give both D'Alembert groups. We checked all 601,819 BTC and 144,954 BCH streaks against individual bets and the stored raise indicator. Under the 5% tolerance, a first nonterminal loss takes the next stake to at least 1.90 times the opening stake. In a streak with no such loss, the largest stake can be at most 1.05/0.95 times the smallest. Consequently, any admissible ordering of the same D'Alembert streak gives the same answer.

For Martingale, qa/BTC-raises.csv and qa/BCH-raises.csv distinguish Yes, No and Unresolved. The unresolved counts are 482 BTC and 70 BCH streaks. The search tests the same member set and may admit internal orders that fail an external boundary condition. We therefore use Unresolved for any failure to certify agreement. In the certainty tables, tests 1 to 3 certify the answer, 4 admits a conflicting internal order and 5 reaches a search limit (21 BTC and five BCH).

## Sensitivity to ordering and betting address

We repeat streak identification under two alternative orders. Both preserve block height and spending dependencies. Among eligible transactions, one chooses the latest position in the block. The other chooses the smallest SHA-256 digest of the lower-case hexadecimal transaction identifier, giving a reproducible shuffle. The address comparison keeps the reference order and follows each player's bets separately at each betting address. A bet elsewhere can therefore interrupt a sequence in the main analysis while leaving the sequence at that address intact.

Each row describes a complete scenario. Streak membership and the number of qualifying streaks can change, so comparisons use each row's own denominator. Finished ahead means a strictly positive final gain in the native currency. Reached target means a gain at least as large as the total stake at the opening step at any point in the streak, assuming sufficient funds.

| Chain | Strategy | Scenario | Streaks | Wagered (USD) | Player net (USD) | Return | Finished ahead | Reached target |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BTC | Flat Betting | Reference | 611,106 | 25,356,663 | −1,040,743 | −4.10% | 47.21% | 34.73% |
| BTC | Flat Betting | Latest eligible | 612,421 | 25,530,035 | −1,089,428 | −4.27% | 47.63% | 36.03% |
| BTC | Flat Betting | Shuffled | 614,092 | 24,799,566 | −1,147,576 | −4.63% | 47.03% | 34.82% |
| BTC | Flat Betting | By address | 768,360 | 100,015,218 | −2,711,827 | −2.71% | 45.59% | 35.36% |
| BTC | Martingale | Reference | 144,282 | 9,593,928 | −2,442,568 | −25.46% | 50.81% | 40.40% |
| BTC | Martingale | Latest eligible | 174,974 | 10,678,514 | −2,605,804 | −24.40% | 51.29% | 42.32% |
| BTC | Martingale | Shuffled | 157,016 | 9,984,799 | −2,510,252 | −25.14% | 50.14% | 40.35% |
| BTC | Martingale | By address | 166,779 | 14,946,698 | −3,623,625 | −24.24% | 49.67% | 39.98% |
| BTC | D'Alembert | Reference | 180,176 | 8,936,673 | −2,721,595 | −30.45% | 41.88% | 36.58% |
| BTC | D'Alembert | Latest eligible | 216,060 | 9,936,065 | −2,958,999 | −29.78% | 41.07% | 37.07% |
| BTC | D'Alembert | Shuffled | 194,458 | 9,339,276 | −2,838,091 | −30.39% | 41.18% | 36.26% |
| BTC | D'Alembert | By address | 227,289 | 13,022,214 | −3,259,486 | −25.03% | 39.26% | 34.88% |
| BCH | Flat Betting | Reference | 159,892 | 33,341,561 | 8,669,908 | 26.00% | 58.01% | 53.70% |
| BCH | Flat Betting | Latest eligible | 159,791 | 33,348,723 | 8,660,139 | 25.97% | 57.96% | 53.73% |
| BCH | Flat Betting | Shuffled | 159,730 | 33,270,490 | 8,659,549 | 26.03% | 57.93% | 53.70% |
| BCH | Flat Betting | By address | 172,504 | 35,753,457 | 9,595,165 | 26.84% | 57.61% | 54.10% |
| BCH | Martingale | Reference | 8,911 | 1,417,146 | −216,057 | −15.25% | 50.43% | 48.76% |
| BCH | Martingale | Latest eligible | 8,971 | 1,433,138 | −210,632 | −14.70% | 51.13% | 49.11% |
| BCH | Martingale | Shuffled | 8,918 | 1,411,053 | −214,285 | −15.19% | 51.23% | 49.01% |
| BCH | Martingale | By address | 10,741 | 1,588,843 | −262,045 | −16.49% | 46.20% | 45.16% |
| BCH | D'Alembert | Reference | 11,366 | 1,424,530 | −362,691 | −25.46% | 34.03% | 36.64% |
| BCH | D'Alembert | Latest eligible | 11,366 | 1,409,908 | −343,614 | −24.37% | 34.71% | 36.92% |
| BCH | D'Alembert | Shuffled | 11,328 | 1,386,612 | −360,440 | −25.99% | 34.75% | 36.96% |
| BCH | D'Alembert | By address | 14,661 | 1,634,225 | −385,911 | −23.61% | 31.41% | 34.14% |

Returns were negative under both progressions on both blockchains in all four analyses. Fewer than half of the streaks under either progression reached a profit equal to the opening stake, even with sufficient funds. Whether a majority of Martingale streaks ended ahead depended on how we followed players across addresses. Under all three player-wide orders, just over half ended ahead on each chain. When we followed each address separately, the shares fell to 49.67% on BTC and 46.20% on BCH.

The choice of history also affected which bets we counted. For example, on BTC, the amount wagered in Flat Betting streaks rose from $25.36 million in the main analysis to $100.02 million when we followed addresses separately. The three player-wide orders identified between 144,282 and 174,974 BTC Martingale streaks. These comparisons describe four specific analyses and do not bound the results over all possible orders.

## Next stakes and flows

For the next transaction we take the stake with the lowest betting output index. Where the numeric BCH game ID could be checked, the selected stakes agreed in all 47,715 complete transactions and all 4,527 eligible next-stake comparisons. Five transactions had a different first output but the same stake. The adjusted loss versus win difference changed from 11.79 to 11.78 percentage points on BTC and from 13.84 to 13.72 on BCH relative to the prior single-bet analysis. The BCH comparison also incorporates the ledger changes.

Figure 4 uses proportional allocation on both sides. The ranges below allow feasible allocations within each transaction, with variable fee attribution on the destination side. They measure dependence on the allocation method and have no sampling interpretation.

| Chain | Prior payouts as a share of stakes | Feasible range | Spent prizes returning to SatoshiDice after fees | Feasible range |
|---|---:|---:|---:|---:|
| BTC | 48.76% | 47.05% to 50.77% | 50.10% | 48.39% to 52.12% |
| BCH | 36.34% | 33.43% to 39.38% | 37.15% | 34.18% to 40.26% |

## Reading and checking the files

* `strategy/*-sensitivity.csv` contains the four scenarios. For each chain and strategy, candidates equal the sum of missing payments, no raise, unresolved raise and retained streaks. Use `streaks` as the denominator of `ahead` and `reached`. Dollar return equals 100 times `result` divided by `wagered`.
* Strategy codes 1, 2 and 3 denote Flat Betting, Martingale and D'Alembert. The files `qa/*-candidates.csv` give complete streaks before the raise filter, with incomplete payments counted separately. The step tolerance checks include incomplete streaks. Subtract `missing_steps` in the reference scenario to recover the main step count. The selection tables show how many progression candidates had a raise. For Flat Betting, steps marked `mixed_or_unknown_outcome` in the input eligibility tables can still qualify because its stake rule ignores the outcome.
* The payments tables report dollar amounts. The targets tables count streaks reaching each profit threshold. The grid gives multiples of the opening stake, with zero denoting any strictly positive gain. For each of the 204 combinations of chain, strategy and target, the endpoints tables also report how many streaks reached the target with starting capital equal to 1, 10, 100 or 1,000 times the opening stake.
* The `behaviour` directory contains the original and revised comparison counts, the adjusted estimates in contrasts (L1-W1) and the game ID checks. The population tables distinguish active players from players with a known stake. BCH-unresolved is the second treatment of the ten deposits. In `qa/*-multi-pairs.csv` we use the prior bet's historical period. A complete transaction requires known acceptance and stake on every candidate in the next transaction. Mixed odds and mixed stakes can overlap.
* The `flows/revised` directory contains denominator checks, allocation bounds and Figure 4 values. One coin equals 100,000,000 satoshis. The calibration tables identify the game's public betting addresses.
* The order audit counts all transactions that define a step or interrupt a sequence, including uncertain actions. The BTC ambiguity table instead counts executed bets, grouped by player and block.
* The `historical` directory contains earlier order diagnostics and parallel address streaks. The latter required simultaneous bets at different addresses, excluded exact duplicates and preceded the raise filter. For the current comparison by address use the `address` rows in the two sensitivity files.
* Run `sha256sum -c results.sha256` from the extracted directory to verify the report and all aggregate tables. The release excludes individual betting histories.
