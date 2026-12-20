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

Each accepted output is a bet. All bets in one transaction form a step. We compare stakes per bet to identify strategies and add all stakes in a step to calculate the required bankroll. Stakes and multipliers must agree within a step. The multiplier can change between steps. Martingale and D'Alembert also require the same known outcome for all bets in a step.

Let `b` and `m` denote the preceding stake per bet and multiplier, and let `m_next` be the multiplier at the next step. The opening stake per bet and multiplier are `b1` and `m1`. Flat Betting repeats `b`. Martingale returns to `b1` after a win and prescribes `b × m / (m_next − 1)` after a loss. Under D'Alembert the level starts at 1, rises by one after a loss and falls by one after a win, with a minimum of 1. The updated level `d` gives a prescribed stake of `d × b1 × (m1 − 1) / (m_next − 1)`.

Each streak contains at least two consecutive steps. We allow a 5% deviation from the prescribed stake. A higher multiplier can reduce the stake needed after a loss, so we check separately whether the player actually raised the stake per bet immediately after any loss. We retain a Martingale or D'Alembert streak only when we can establish such a raise. We exclude 515 additional BCH Flat Betting streaks because payments were incomplete.

In total we retain 1,175,458 streaks across the three strategies. The following counts partition the progression candidates with complete payments.

| Chain | Strategy | Candidates | No raise | Unresolved | Retained |
| --- | --- | ---: | ---: | ---: | ---: |
| BTC | Martingale | 650,535 | 500,563 | 992 | 148,980 |
| BTC | D'Alembert | 618,456 | 434,834 | 4 | 183,618 |
| BCH | Martingale | 181,163 | 171,283 | 106 | 9,774 |
| BCH | D'Alembert | 151,022 | 139,164 | 0 | 11,858 |

The following results include every step of each retained streak. The profitable share uses gains in satoshis. Return equals 100 times the total net result divided by the total stake, both converted to USD at bet-date prices. Overlapping strategies count a shared bet once each.

| Chain | Strategy | Streaks | Finished ahead | Wagered (USD) | Player net (USD) | Return |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| BTC | Flat Betting | 636,506 | 46.61% | 29,684,295 | −1,318,197 | −4.44% |
| BTC | Martingale | 148,980 | 50.56% | 10,794,259 | −2,803,053 | −25.97% |
| BTC | D'Alembert | 183,618 | 41.91% | 9,329,684 | −2,824,766 | −30.28% |
| BCH | Flat Betting | 184,722 | 55.69% | 36,723,353 | 9,747,477 | 26.54% |
| BCH | Martingale | 9,774 | 49.72% | 1,526,618 | −235,275 | −15.41% |
| BCH | D'Alembert | 11,858 | 34.42% | 1,487,404 | −370,145 | −24.89% |

The payments tables separate net results at the opening step from those over the remaining steps. Both amounts include all bets committed at the corresponding steps.

## Bankroll and profit targets

We start at the opening step, even when a profit precedes the first raise. The first two numeric columns count streaks that ever went ahead and the subset ending at that first profit. The last three count streaks reaching a profit equal to the opening stake with the indicated starting bankroll. Divide each count by the corresponding total in the preceding table to reproduce the shares of all retained streaks. Figure 6 uses the first crossing of each of the 34 targets, with immediately reusable payments.

| Chain | Strategy | Ever ahead | Ended at first profit | Target with 1× | Target with 10× | Target with sufficient funds |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| BTC | Flat Betting | 409,766 | 35,603 | 184,695 | 224,338 | 224,993 |
| BTC | Martingale | 91,318 | 43,201 | 13,247 | 58,459 | 60,518 |
| BTC | D'Alembert | 98,490 | 44,876 | 17,982 | 67,007 | 67,207 |
| BCH | Flat Betting | 153,806 | 3,524 | 96,350 | 101,730 | 101,862 |
| BCH | Martingale | 5,485 | 2,746 | 915 | 4,171 | 4,734 |
| BCH | D'Alembert | 5,140 | 2,692 | 1,287 | 4,240 | 4,353 |

These shares describe the selected histories. Classification depends on subsequent play and cannot establish the effect of a raise.

## Supplementary comparison excluding bets shared with Flat Betting

For each retained progression we split individual bets by membership in a complete Flat Betting streak. We preserve the original streak boundaries. A bet that satisfies both progressions and falls outside Flat Betting remains in both rows for its chain.

| Chain | Strategy | Shared bets | Shared net (USD) | Remaining bets | Remaining stake (USD) | Remaining net (USD) | Remaining return |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BTC | Martingale | 181,644 | −468,834 | 318,118 | 9,006,328 | −2,334,219 | −25.92% |
| BTC | D'Alembert | 181,624 | −389,502 | 316,626 | 7,627,743 | −2,435,264 | −31.93% |
| BCH | Martingale | 14,861 | −9,522 | 22,009 | 1,252,145 | −225,753 | −18.03% |
| BCH | D'Alembert | 11,262 | −24,048 | 20,506 | 1,187,782 | −346,097 | −29.14% |

In strategy/BTC-flat-overlap.csv and strategy/BCH-flat-overlap.csv, rule 2 denotes Martingale and rule 3 denotes D'Alembert. Rows with shared_flat=false give the remaining bets. Return is 100 times the net result divided by the amount wagered on those bets. The analysis uses unrounded USD amounts at bet-date prices. Rounding each reported amount separately can produce a one-dollar difference in the sum.

## Changes in the multiplier

We count a retained streak once if at least one step has a different multiplier from the opening step. The denominator is all retained streaks of that strategy on that blockchain.

| Chain | Strategy | Streaks | With a change | Share |
| --- | --- | ---: | ---: | ---: |
| BTC | Flat Betting | 636,506 | 97,424 | 15.31% |
| BTC | Martingale | 148,980 | 7,420 | 4.98% |
| BTC | D'Alembert | 183,618 | 4,496 | 2.45% |
| BCH | Flat Betting | 184,722 | 50,875 | 27.54% |
| BCH | Martingale | 9,774 | 1,284 | 13.14% |
| BCH | D'Alembert | 11,858 | 682 | 5.75% |

## Candidate checks

The files `qa/*-raises.csv` and `qa/*-dalembert-raises.csv` report the counts and amounts for the Martingale and D'Alembert candidates. We test whether the same set of steps can satisfy the progression in another admissible order and give a different answer about a raise. The search can admit internal orders that fail a condition at the streak boundary. A conflicting answer or a search limit leaves the classification unresolved. In `qa/*-certainty.csv` the test codes below 4 certify the answer, 4 admits a conflicting answer, and 5 indicates a search limit.

## Sensitivity to ordering and betting address

We repeat streak identification under two alternative orders. Both preserve block height and spending dependencies. Among eligible transactions, one chooses the latest position in the block. The other chooses the smallest SHA-256 digest of the lower-case hexadecimal transaction identifier, giving a reproducible shuffle. The address comparison keeps the reference order and follows each player's bets separately at each betting address. A bet elsewhere can therefore interrupt a sequence in the main analysis while leaving the sequence at that address intact.

Each row describes a complete scenario. Streak membership and the number of qualifying streaks can change, so comparisons use each row's own denominator. Finished ahead means a strictly positive final gain in the native currency. Reached target means a gain at least as large as the total stake at the opening step at any point in the streak, assuming sufficient funds.

| Chain | Strategy | Scenario | Streaks | Wagered (USD) | Player net (USD) | Return | Finished ahead | Reached target |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BTC | Flat Betting | Reference | 636,506 | 29,684,295 | −1,318,197 | −4.44% | 46.61% | 35.35% |
| BTC | Flat Betting | Latest eligible | 637,312 | 29,869,614 | −1,360,948 | −4.56% | 47.04% | 36.60% |
| BTC | Flat Betting | Shuffled | 639,415 | 29,005,004 | −1,294,592 | −4.46% | 46.45% | 35.42% |
| BTC | Flat Betting | By address | 768,367 | 100,017,715 | −2,711,918 | −2.71% | 45.59% | 35.37% |
| BTC | Martingale | Reference | 148,980 | 10,794,259 | −2,803,053 | −25.97% | 50.56% | 40.62% |
| BTC | Martingale | Latest eligible | 179,598 | 11,791,938 | −2,826,993 | −23.97% | 51.01% | 42.48% |
| BTC | Martingale | Shuffled | 161,588 | 11,077,208 | −2,713,406 | −24.50% | 49.93% | 40.60% |
| BTC | Martingale | By address | 166,814 | 14,946,172 | −3,622,636 | −24.24% | 49.67% | 39.98% |
| BTC | D'Alembert | Reference | 183,618 | 9,329,684 | −2,824,766 | −30.28% | 41.91% | 36.60% |
| BTC | D'Alembert | Latest eligible | 219,541 | 10,371,019 | −3,067,520 | −29.58% | 41.08% | 37.10% |
| BTC | D'Alembert | Shuffled | 197,935 | 9,753,683 | −2,954,014 | −30.29% | 41.19% | 36.30% |
| BTC | D'Alembert | By address | 227,380 | 13,023,588 | −3,259,852 | −25.03% | 39.26% | 34.88% |
| BCH | Flat Betting | Reference | 184,722 | 36,723,353 | 9,747,477 | 26.54% | 55.69% | 55.14% |
| BCH | Flat Betting | Latest eligible | 184,681 | 36,730,448 | 9,705,259 | 26.42% | 55.65% | 55.15% |
| BCH | Flat Betting | Shuffled | 184,576 | 36,626,363 | 9,712,797 | 26.52% | 55.62% | 55.12% |
| BCH | Flat Betting | By address | 172,506 | 35,753,508 | 9,595,176 | 26.84% | 57.61% | 54.10% |
| BCH | Martingale | Reference | 9,774 | 1,526,618 | −235,275 | −15.41% | 49.72% | 48.43% |
| BCH | Martingale | Latest eligible | 9,851 | 1,546,102 | −235,357 | −15.22% | 50.40% | 48.95% |
| BCH | Martingale | Shuffled | 9,776 | 1,528,078 | −238,437 | −15.60% | 50.47% | 48.91% |
| BCH | Martingale | By address | 10,741 | 1,588,846 | −262,048 | −16.49% | 46.20% | 45.16% |
| BCH | D'Alembert | Reference | 11,858 | 1,487,404 | −370,145 | −24.89% | 34.42% | 36.71% |
| BCH | D'Alembert | Latest eligible | 11,898 | 1,474,015 | −355,434 | −24.11% | 35.02% | 36.93% |
| BCH | D'Alembert | Shuffled | 11,845 | 1,447,868 | −368,151 | −25.43% | 35.07% | 36.98% |
| BCH | D'Alembert | By address | 14,665 | 1,634,236 | −385,922 | −23.61% | 31.40% | 34.13% |

Across all four scenarios, both Martingale and D'Alembert yielded negative returns on both chains. Fewer than half of the streaks under either progression reached a profit equal to the opening stake even with sufficient funds.

The share of Martingale streaks that finished ahead crossed 50% when we changed the order. On BTC this share fell from 50.56% in the reference order to 49.93% in the shuffled order. On BCH it rose from 49.72% to 50.47%. Following addresses separately gave 49.67% on BTC and 46.20% on BCH. The choice of history also affected which stakes we counted. For example, on BTC the amount wagered in Flat Betting streaks rose from $29.68 million in the main analysis to $100.02 million by address. These comparisons describe four specific analyses and do not bound the results over all possible orders.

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
* The `qa/*-switches.csv` tables count retained streaks with at least one change of multiplier. In the bands tables, `changed_odds` counts individual steps with a multiplier different from the opening one. The bands audit also includes steps without complete payments.
* The order audit counts all transactions that define a step or interrupt a sequence, including uncertain actions. The BTC ambiguity table instead counts executed bets, grouped by player and block.
* The `historical` directory contains earlier order diagnostics and parallel address streaks. The latter required simultaneous bets at different addresses, excluded exact duplicates and preceded the raise filter. For the current comparison by address use the `address` rows in the two sensitivity files.
* Run `sha256sum -c results.sha256` from the extracted directory to verify the report and all aggregate tables. The release excludes individual betting histories.
