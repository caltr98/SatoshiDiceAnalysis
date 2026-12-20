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

| Chain | Strategy | Reference streaks | Gain in USD |
|---|---|---:|---:|
| BTC | Flat Betting | 768,360 | −2,711,827 |
| BTC | Martingale | 605,362 | 1,259,026 |
| BTC | D'Alembert | 601,819 | 2,740,422 |
| BCH | Flat Betting | 172,504 | 9,595,165 |
| BCH | Martingale | 151,456 | 9,801,763 |
| BCH | D'Alembert | 144,954 | 9,759,927 |

The reference order determines the main streaks. After the opening step, players lost money under all three rules on BTC and gained money under all three on BCH. The earlier order sensitivity files remain available for auditing.

## Excluding bets shared with Flat Betting

For each progression we split individual bets according to whether the same betting output belonged to a Flat Betting streak. We keep the original streak boundaries. A bet that fits both progressions and falls outside Flat Betting remains in both rows for its chain. Adding the rows would double count these bets.

| Chain | Progression | Bets shared with Flat Betting | Net on shared bets (USD) | Remaining bets | Staked on remaining bets (USD) | Net on remaining bets (USD) | Return on remaining bets |
|---|---|---:|---:|---:|---:|---:|---:|
| BTC | Martingale | 1,641,760 | 3,311,924 | 308,000 | 8,053,486 | −2,052,898 | −25.49% |
| BTC | D'Alembert | 1,354,967 | 5,018,810 | 309,866 | 7,267,163 | −2,278,388 | −31.35% |
| BCH | Martingale | 468,221 | 10,014,734 | 22,682 | 1,245,523 | −212,972 | −17.10% |
| BCH | D'Alembert | 383,577 | 10,120,127 | 21,699 | 1,203,713 | −360,201 | −29.92% |

In strategy/BTC-flat-overlap.csv and strategy/BCH-flat-overlap.csv, rule 2 denotes Martingale and rule 3 denotes D'Alembert. Rows with shared_flat=false give the remaining bets. Return is 100 times the net result divided by the amount wagered on those bets. The analysis uses unrounded USD amounts at bet-date prices. Rounding each reported amount separately can produce a one-dollar difference in the sum.

## Whole streaks with a raise after a loss

Table 10 includes every bet in the streak, including bets shared with Flat Betting. The player must have staked more per bet immediately after a loss at least once within the streak. The profitable share counts streaks with strictly positive net in the chain currency. Return equals 100 times the total bet-date USD net divided by the total bet-date USD stake. Classification depends on earlier losses, so this comparison alone does not measure the causal effect of raising the stake.

| Chain | Strategy | Streaks with a raise | Profitable | Share profitable | Wagered (USD) | Net (USD) | Return |
|---|---|---:|---:|---:|---:|---:|---:|
| BTC | Martingale | 144,282 | 73,316 | 50.81% | 9,593,928 | −2,442,568 | −25.46% |
| BTC | D'Alembert | 180,176 | 75,460 | 41.88% | 8,936,673 | −2,721,595 | −30.45% |
| BCH | Martingale | 8,911 | 4,494 | 50.43% | 1,417,146 | −216,057 | −15.25% |
| BCH | D'Alembert | 11,366 | 3,868 | 34.03% | 1,424,530 | −362,691 | −25.46% |

The files qa/BTC-dalembert-raises.csv and qa/BCH-dalembert-raises.csv give both D'Alembert groups. We checked all 601,819 BTC and 144,954 BCH streaks against individual bets and the stored raise indicator. Under the 5% tolerance, a first nonterminal loss takes the next stake to at least 1.90 times the opening stake. In a streak with no such loss, the largest stake can be at most 1.05/0.95 times the smallest. Consequently, any admissible ordering of the same D'Alembert streak gives the same answer.

For Martingale, qa/BTC-raises.csv and qa/BCH-raises.csv distinguish Yes, No and Unresolved. The unresolved counts are 482 BTC and 70 BCH streaks. The search tests the same member set and may admit internal orders that fail an external boundary condition. We therefore use Unresolved for any failure to certify agreement. In the certainty tables, tests 1 to 3 certify the answer, 4 admits a conflicting internal order and 5 reaches a search limit (21 BTC and five BCH).

## Parallel address progressions

The separate address analysis requires simultaneous bets at different addresses in at least one step. After removing exact duplicates, it finds 185,274 BTC and 3,656 BCH Martingale streaks and 164,883 BTC and 2,627 BCH D'Alembert streaks. These can share bets with the primary analysis. Among complete multi-output transactions, 378,365 on BTC and 7,190 on BCH involved different multipliers, including transactions that also mixed stake sizes.

## Next stakes and flows

For the next transaction we take the stake with the lowest betting output index. Where the numeric BCH game ID could be checked, the selected stakes agreed in all 47,715 complete transactions and all 4,527 eligible next-stake comparisons. Five transactions had a different first output but the same stake. The adjusted loss versus win difference changed from 11.79 to 11.78 percentage points on BTC and from 13.84 to 13.72 on BCH relative to the prior single-bet analysis. The BCH comparison also incorporates the ledger changes.

Figure 4 uses proportional allocation on both sides. The ranges below allow feasible allocations within each transaction, with variable fee attribution on the destination side. They measure dependence on the allocation method and have no sampling interpretation.

| Chain | Prior payouts as a share of stakes | Feasible range | Spent prizes returning to SatoshiDice after fees | Feasible range |
|---|---:|---:|---:|---:|
| BTC | 48.76% | 47.05% to 50.77% | 50.10% | 48.39% to 52.12% |
| BCH | 36.34% | 33.43% to 39.38% | 37.15% | 34.18% to 40.26% |

## Reading and checking the files

* qa contains the payment audit, aggregate raise classifications and ordering checks. The multi-pairs tables use the prior bet's historical period. In those tables complete requires known acceptance and stake on every candidate in the next transaction. Mixed odds and mixed stakes can overlap.
* strategy uses rule 1 for Flat Betting, 2 for Martingale and 3 for D'Alembert. The parallel files are the separate address analysis. See the payments tables for USD, the targets tables for counts and the grid for the opening-stake multiples. The endpoints tables include four bankroll checks per target.
* behaviour contains the original and revised comparison counts, the adjusted estimates in contrasts (L1-W1), and the game ID checks. The population tables distinguish active players from players with a known stake. BCH-unresolved is the second computation.
* flows/revised contains the two denominator checks, allocation bounds and Figure 4 values. One coin equals 100,000,000 satoshis. The calibration tables identify the game's public betting addresses.
* The checks covered the two ledgers, all primary and secondary progression rules, both raise classifications, the 394,147 complete BCH streaks certified to have stable membership, and 1,020 figure endpoint and budget comparisons. No player histories are included. Run sha256sum -c results.sha256 from the extracted directory to verify the files.
