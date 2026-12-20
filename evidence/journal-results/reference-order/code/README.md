# SatoshiDice journal review, 20 December 2026

The observation window ends at BTC block 478,558 and BCH block 980,113. The estimates describe the bets we could identify. The data do not establish the order of the player's decisions within a block or whether the player already knew an outcome when betting again.

## Two treatments of the ten deposits

The ten deposits totalled 0.0075 BCH. The players received 0.028095 BCH, or 0.020595 BCH above the amount sent. Each transfer exceeded its deposit but differed from the scheduled prize. For presentation the draft counts these as wins. The second computation leaves execution unresolved. Neither computation assigns an accepted stake or an ordinary prize to these ten deposits.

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

Neither treatment changes the main strategy streaks, their gains or the flow estimates. Both interrupt any progression that would require the missing stake. In the separate address analysis the unresolved treatment removes a two-bet streak for each of the two progression rules. The two removed streaks each account for about $0.43 in stakes and $0.02 in gains.

## Payment reconciliation

Across 4,504,944 BCH outpoints, 4,477,242 were outside the correction groups and their checked fields stayed unchanged. We withdrew 13,144 losses supported only by recomputed draws. That removes 52.07389662 BCH of stakes and the corresponding losses. Chain evidence identified 14,507 additional scheduled wins, including 919 with operator warnings. For 41 already recorded wins with payment questions we located 40 prizes. One payment remains unknown.

For the 26 games paid twice, the prize is the first payment at settlement. The second transfers total 1.38625 BCH and remain separate. The bridge in flows/revised/BCH_ledger_bridge.csv distinguishes ordinary net (delta_gain), net settlement (delta_settlement) and traced transfers including the later payments (delta_observed), all in satoshis. Supplementary population cash fields reflect settlement accounting. Do not use them as a total of all traced receipts.

The observed BCH win rate exceeds the expected rate by 0.107 percentage points (95% interval 0.037 to 0.178). When a record is missing, a payment can establish a win. Absence of a payment alone cannot establish a loss. This asymmetry can raise the measured win rate.

## Strategy results and order

Within each player's history we order by height and repeatedly take the eligible transaction with the lowest block position, respecting direct and indirect spending paths. Outputs in a single transaction are simultaneous. The stake per bet determines the progression. The entire amount committed enters the bankroll. Flat Betting follows an address, while Martingale and D'Alembert follow the player across addresses.

The main analysis includes the 1,285,599 streaks in Table 7. We require complete payments for all three strategies. This excludes 509 additional BCH Flat Betting streaks. For Martingale and D'Alembert we also require at least one increase in the stake per bet immediately after a loss. Table 10 shows the selection.

| Chain | Strategy | Candidates | No raise | Unresolved | Retained |
| --- | --- | ---: | ---: | ---: | ---: |
| BTC | Martingale | 605,362 | 460,598 | 482 | 144,282 |
| BTC | D'Alembert | 601,819 | 421,643 | 0 | 180,176 |
| BCH | Martingale | 151,456 | 142,475 | 70 | 8,911 |
| BCH | D'Alembert | 144,954 | 133,588 | 0 | 11,366 |

The following results include every step of each retained streak. The profitable share uses gains in satoshis. Return equals 100 times the total net result divided by the total stake, both converted to USD at bet-date prices. Overlapping strategies count a shared bet once each.

| Chain | Strategy | Streaks | Finished ahead | Wagered (USD) | Player net (USD) | Return |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| BTC | Flat Betting | 768,360 | 45.59% | 100,015,218 | −2,711,827 | −2.71% |
| BTC | Martingale | 144,282 | 50.81% | 9,593,928 | −2,442,568 | −25.46% |
| BTC | D'Alembert | 180,176 | 41.88% | 8,936,673 | −2,721,595 | −30.45% |
| BCH | Flat Betting | 172,504 | 57.61% | 35,753,457 | 9,595,165 | 26.84% |
| BCH | Martingale | 8,911 | 50.43% | 1,417,146 | −216,057 | −15.25% |
| BCH | D'Alembert | 11,366 | 34.03% | 1,424,530 | −362,691 | −25.46% |

Players lost money both at the opening step and over the remaining steps under each progression on both chains. The payment tables give the breakdown in Table 9.

## Bankroll and profit targets

We start at the opening step, even when a profit precedes the first raise. The first two numeric columns count streaks that ever went ahead and the subset ending at that first profit. The last three count streaks reaching a profit equal to the opening stake with the indicated starting bankroll. Divide each count by the corresponding total in the preceding table to reproduce the shares of all retained streaks. Figure 6 uses the first crossing of each of the 34 targets, with immediately reusable payments.

| Chain | Strategy | Ever ahead | Ended at first profit | Target with 1× | Target with 10× | Target with sufficient funds |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| BTC | Flat Betting | 476,956 | 42,577 | 211,073 | 269,882 | 271,715 |
| BTC | Martingale | 88,472 | 42,645 | 12,530 | 56,411 | 58,284 |
| BTC | D'Alembert | 96,582 | 43,985 | 17,648 | 65,878 | 65,903 |
| BCH | Flat Betting | 141,007 | 3,649 | 87,624 | 93,199 | 93,327 |
| BCH | Martingale | 5,001 | 2,636 | 795 | 3,881 | 4,345 |
| BCH | D'Alembert | 4,872 | 2,579 | 1,235 | 4,086 | 4,164 |

A larger share of D'Alembert streaks reached this target with only the opening stake available. With sufficient funds a larger share of Martingale streaks reached it. This comparison describes the selected histories. Classification depends on subsequent play and cannot establish the effect of a raise.

## Supplementary comparison excluding bets shared with Flat Betting

For each retained progression we split individual bets by membership in a complete Flat Betting streak. We preserve the original streak boundaries. A bet that satisfies both progressions and falls outside Flat Betting remains in both rows for its chain.

| Chain | Strategy | Shared bets | Shared net (USD) | Remaining bets | Remaining stake (USD) | Remaining net (USD) | Remaining return |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BTC | Martingale | 173,883 | −389,983 | 307,835 | 8,051,815 | −2,052,585 | −25.49% |
| BTC | D'Alembert | 179,395 | −443,556 | 309,703 | 7,265,496 | −2,278,039 | −31.35% |
| BCH | Martingale | 12,702 | −11,434 | 20,799 | 1,184,673 | −204,623 | −17.27% |
| BCH | D'Alembert | 10,501 | −10,141 | 19,916 | 1,143,560 | −352,550 | −30.83% |

In strategy/BTC-flat-overlap.csv and strategy/BCH-flat-overlap.csv, rule 2 denotes Martingale and rule 3 denotes D'Alembert. Rows with shared_flat=false give the remaining bets. Return is 100 times the net result divided by the amount wagered on those bets. The analysis uses unrounded USD amounts at bet-date prices. Rounding each reported amount separately can produce a one-dollar difference in the sum.

## Candidate checks

The files qa/BTC-dalembert-raises.csv and qa/BCH-dalembert-raises.csv give both D'Alembert groups. We checked all 601,819 BTC and 144,954 BCH streaks against individual bets and the stored raise indicator. Under the 5% tolerance, a first nonterminal loss takes the next stake to at least 1.90 times the opening stake. In a streak with no such loss, the largest stake can be at most 1.05/0.95 times the smallest. Consequently, any admissible ordering of the same D'Alembert streak gives the same answer.

For Martingale, qa/BTC-raises.csv and qa/BCH-raises.csv distinguish Yes, No and Unresolved. The unresolved counts are 482 BTC and 70 BCH streaks. The search tests the same member set and may admit internal orders that fail an external boundary condition. We therefore use Unresolved for any failure to certify agreement. In the certainty tables, tests 1 to 3 certify the answer, 4 admits a conflicting internal order and 5 reaches a search limit (21 BTC and five BCH).

## Parallel address progressions

This supplementary analysis applies the original candidate rules before the raise filter. It requires simultaneous bets at different addresses in at least one step. After removing exact duplicates, it finds 185,274 BTC and 3,656 BCH Martingale streaks and 164,883 BTC and 2,627 BCH D'Alembert streaks. These can share bets with the primary analysis. Among complete multi-output transactions, 378,365 on BTC and 7,190 on BCH involved different multipliers, including transactions that also mixed stake sizes.

## Next stakes and flows

For the next transaction we take the stake with the lowest betting output index. Where the numeric BCH game ID could be checked, the selected stakes agreed in all 47,715 complete transactions and all 4,527 eligible next-stake comparisons. Five transactions had a different first output but the same stake. The adjusted loss versus win difference changed from 11.79 to 11.78 percentage points on BTC and from 13.84 to 13.72 on BCH relative to the prior single-bet analysis. The BCH comparison also incorporates the ledger changes.

Figure 4 uses proportional allocation on both sides. The ranges below allow feasible allocations within each transaction, with variable fee attribution on the destination side. They measure dependence on the allocation method and have no sampling interpretation.

| Chain | Prior payouts as a share of stakes | Feasible range | Spent prizes returning to SatoshiDice after fees | Feasible range |
|---|---:|---:|---:|---:|
| BTC | 48.76% | 47.05% to 50.77% | 50.10% | 48.39% to 52.12% |
| BCH | 36.34% | 33.43% to 39.38% | 37.15% | 34.18% to 40.26% |

## Reading and checking the files

* `qa/*-candidates.csv` gives the counts and amounts before the raise filter. The earlier order sensitivity checks also refer to the candidates. The qa directory contains the payment audit, aggregate raise classifications and ordering checks. The multi-pairs tables use the prior bet's historical period. In those tables complete requires known acceptance and stake on every candidate in the next transaction. Mixed odds and mixed stakes can overlap.
* strategy uses rule 1 for Flat Betting, 2 for Martingale and 3 for D'Alembert. The parallel files and rows marked side=true describe the separate address analysis. Files ending in -selection.csv give the four counts in Table 10. See the payments tables for USD, the targets tables for counts and the grid for the opening-stake multiples. The endpoints tables include four bankroll checks per target.
* behaviour contains the original and revised comparison counts, the adjusted estimates in contrasts (L1-W1), and the game ID checks. The population tables distinguish active players from players with a known stake. BCH-unresolved is the second computation.
* flows/revised contains the two denominator checks, allocation bounds and Figure 4 values. One coin equals 100,000,000 satoshis. The calibration tables identify the game's public betting addresses.
* The checks covered the two ledgers, all primary and secondary progression rules, both raise classifications, the 394,147 complete BCH candidates certified to have stable membership, and 1,020 figure endpoint and budget comparisons. No player histories are included. Run sha256sum -c results.sha256 from the extracted directory to verify the files.
