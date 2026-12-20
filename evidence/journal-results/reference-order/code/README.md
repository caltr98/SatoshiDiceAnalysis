# SatoshiDice journal analysis

The observation window ends at BTC block 478,558 and BCH block 980,113. The estimates describe the bets we could identify. The data do not establish the order of the player's decisions within a block or whether the player already knew an outcome when betting again.

## Checks on the journal results

The companion [sensitivity analyses](https://github.com/caltr98/SatoshiDiceAnalysis/tree/main/evidence/journal-results/reference-order/review-12) separate returns before and from the first raise, assess losses on BCH, compare matching with permuted outcomes and check the effects of timing, player concentration and overlapping histories. The whole-streak results below use the original reference order. From the first raise onward the return ordering reverses on both chains. On BTC, Martingale and D'Alembert returns are −3.85% and −1.39%. On BCH they are −1.39% and −1.05%. At a bankroll and profit target of one opening stake, all Martingale successes and all but 18 BTC and seven BCH D'Alembert successes preceded that raise.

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

The estimates of flows are unchanged across the two treatments. In the individual analysis, each of the ten deposits lacks a known stake under either treatment. Verified bets in the same transaction remain eligible.

## Payment reconciliation

Across 4,504,944 BCH outpoints, 4,477,242 were outside the correction groups and their checked fields stayed unchanged. We withdrew 13,144 losses supported only by recomputed draws. That removes 52.07389662 BCH of stakes and the corresponding losses. Chain evidence identified 14,507 additional scheduled wins, including 919 with operator warnings. For 41 already recorded wins with payment questions we located 40 prizes. One payment remains unknown.

For the 26 games paid twice, the prize is the first payment at settlement. The second transfers total 1.38625 BCH and remain separate. The bridge in flows/revised/BCH_ledger_bridge.csv distinguishes ordinary net (delta_gain), net settlement (delta_settlement) and traced transfers including the later payments (delta_observed), all in satoshis. Supplementary population cash fields reflect settlement accounting. Do not use them as a total of all traced receipts.

The observed BCH win rate exceeds the expected rate by 0.107 percentage points (95% interval 0.037 to 0.178). When a record is missing, a payment can establish a win. For multi-output deposits there is no corresponding way to recover a loss. This asymmetry can raise the measured win rate. For single-output deposits we check the spender, settlement coverage, wallet return and evidence of separate transfers. The full audit distinguishes inferred losses from those supported by operator records.

## Main analysis of individual betting sequences

For each player on each blockchain, we follow betting transactions across all addresses. We process blocks in increasing order of height. In each block, a transaction becomes eligible when we have placed all its direct and indirect predecessors. The reference order chooses the eligible transaction listed first in the block.

Of the 6,356,403 BTC bets, 4,517,927 (71.08%) occurred in blocks where the player's betting transactions admitted more than one order. We count every bet in such a group, including those with a fixed position. This percentage measures how often the order is ambiguous at the group level. It does not estimate how often a miner changed the order of the player's bets.

Each accepted betting output is one bet. Outputs of the same transaction are simultaneous and may belong to separate streaks. For each strategy we match individual bets between consecutive player transactions. A verified sibling remains eligible if another output is unresolved. Rejected bets are skipped. A transaction with no usable bet interrupts the sequence for that strategy. Each unmatched prior bet ends its history, and each unmatched current bet can start another.

A link requires a known positive stake and multiplier and a successor stake within 5% of the prescribed amount. Martingale and D'Alembert also require a known outcome and a multiplier above one. We first maximise the number of links, then maximise links at the same address and finally minimise total absolute relative stake error. The original matching rule uses ascending output positions to resolve remaining ties. No bet enters more than one streak per strategy. The selected links describe plausible histories. They do not identify which bets a player meant to continue.

Let `b` and `m` denote the preceding stake per bet and multiplier, and let `m_next` be the multiplier at the next step. The opening stake per bet and multiplier are `b1` and `m1`. Flat Betting repeats `b`. Martingale returns to `b1` after a win and prescribes `b × m / (m_next − 1)` after a loss. Under D'Alembert the level starts at 1, rises by one after a loss and falls by one after a win, with a minimum of 1. The updated level `d` gives a prescribed stake of `d × b1 × (m1 − 1) / (m_next − 1)`.

A candidate consists of at least two linked bets. A higher multiplier can reduce the prescribed stake after a loss. For Martingale and D'Alembert we therefore require a verified increase in the observed stake immediately after a loss. We retain all complete Flat Betting candidates. We exclude 515 additional BCH Flat Betting streaks because payments were incomplete.

In total we retain 1,611,885 streaks, counting each strategy separately. The following counts partition the progression candidates with complete payments.

| Chain | Strategy | Candidates | No raise | Unresolved | Retained |
| --- | --- | ---: | ---: | ---: | ---: |
| BTC | Martingale | 864,659 | 691,476 | 2,836 | 170,347 |
| BTC | D'Alembert | 843,938 | 624,263 | 10 | 219,665 |
| BCH | Martingale | 313,293 | 299,014 | 718 | 13,561 |
| BCH | D'Alembert | 223,659 | 198,208 | 0 | 25,451 |

The following results include every step of each retained streak. The profitable share uses gains in satoshis. Return equals 100 times the total net result divided by the total stake, both converted to USD at bet-date prices. Overlapping strategies count a shared bet once each.

| Chain | Strategy | Streaks | Finished ahead | Wagered (USD) | Player net (USD) | Return |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| BTC | Flat Betting | 824,810 | 43.28% | 101,922,737 | −2,580,718 | −2.53% |
| BTC | Martingale | 170,347 | 49.39% | 18,587,956 | −3,392,282 | −18.25% |
| BTC | D'Alembert | 219,665 | 39.68% | 16,443,963 | −3,129,728 | −19.03% |
| BCH | Flat Betting | 358,051 | 36.98% | 36,710,252 | 9,799,989 | 26.70% |
| BCH | Martingale | 13,561 | 39.04% | 1,604,069 | −241,178 | −15.04% |
| BCH | D'Alembert | 25,451 | 22.10% | 1,928,048 | −424,398 | −22.01% |

The payments tables separate the result on the opening bet from the sum over later bets in that individual streak.

## Bankroll and profit targets

Each bankroll funds the accepted stakes of one individual matched streak with immediate reuse of payments. It excludes transaction fees, temporary advances for excess stakes and other simultaneous commitments. We start at the opening bet, even when a profit precedes the first raise. The first two numeric columns count streaks that ever went ahead and the subset ending at that first profit. The last three count streaks reaching a profit equal to the opening stake with the indicated starting bankroll. Divide each count by the corresponding total in the preceding table to reproduce the shares of all retained streaks. Figure 3 uses the first crossing of each of the 34 targets, with immediately reusable payments.

| Chain | Strategy | Ever ahead | Ended at first profit | Target with 1× | Target with 10× | Target with sufficient funds |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| BTC | Flat Betting | 491,455 | 44,651 | 216,722 | 276,961 | 278,447 |
| BTC | Martingale | 101,932 | 47,787 | 15,445 | 65,884 | 68,554 |
| BTC | D'Alembert | 110,874 | 50,462 | 20,757 | 75,568 | 76,709 |
| BCH | Flat Betting | 192,609 | 7,039 | 106,871 | 123,052 | 123,395 |
| BCH | Martingale | 5,991 | 3,043 | 1,024 | 4,526 | 5,186 |
| BCH | D'Alembert | 6,750 | 3,499 | 1,844 | 5,791 | 5,937 |

These shares describe the selected histories. Classification depends on subsequent play and cannot establish the effect of a raise.

## Supplementary comparison excluding bets shared with Flat Betting

For each retained progression we split individual bets by membership in a complete Flat Betting streak. We preserve the original streak boundaries. A bet that satisfies both progressions and falls outside Flat Betting remains in both rows for its chain.

| Chain | Strategy | Shared bets | Shared net (USD) | Remaining bets | Remaining stake (USD) | Remaining net (USD) | Remaining return |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BTC | Martingale | 230,180 | −631,444 | 341,998 | 11,249,268 | −2,760,838 | −24.54% |
| BTC | D'Alembert | 234,228 | −249,841 | 354,023 | 9,539,329 | −2,879,887 | −30.19% |
| BCH | Martingale | 17,997 | −5,633 | 27,779 | 1,303,559 | −235,545 | −18.07% |
| BCH | D'Alembert | 21,813 | −9,892 | 38,443 | 1,444,499 | −414,506 | −28.70% |

In `individual/BTC-flat-overlap.csv` and `individual/BCH-flat-overlap.csv`, rule 2 denotes Martingale and rule 3 denotes D'Alembert. Rows with shared_flat=false give the remaining bets. Return is 100 times the net result divided by the amount wagered on those bets. The analysis uses unrounded USD amounts at bet-date prices. Rounding each reported amount separately can produce a one-dollar difference in the sum.

## Changes in the multiplier

We count each retained streak once if the multiplier changes between its bets. A transaction containing different multipliers may contribute a bet to a streak whose own multiplier stays fixed. The denominator is all retained streaks of that strategy on that blockchain.

| Chain | Strategy | Streaks | With a change | Share |
| --- | --- | ---: | ---: | ---: |
| BTC | Flat Betting | 824,810 | 137,836 | 16.71% |
| BTC | Martingale | 170,347 | 18,642 | 10.94% |
| BTC | D'Alembert | 219,665 | 15,440 | 7.03% |
| BCH | Flat Betting | 358,051 | 106,206 | 29.66% |
| BCH | Martingale | 13,561 | 4,294 | 31.66% |
| BCH | D'Alembert | 25,451 | 989 | 3.89% |

## Candidate checks

The reference files `matching/reference-*-certification.csv` report both progression checks. We vary the admissible order of the bets in the matched candidate while keeping its membership fixed. A conflicting answer or a search limit leaves the raise unresolved. Codes 1 through 3 certify the answer, 4 admits a conflicting answer and 5 indicates a search limit. The separate sensitivity runs below rebuild the matches themselves.

## Sensitivity to ordering and matching

We compare three transaction orders with four matching rules. All three orders preserve block heights and direct and indirect spending paths. When several transactions are eligible, we choose the earliest block position, the latest block position or the smallest SHA-256 digest of the displayed lowercase transaction identifier.

The original output rule prioritises address continuity over stake accuracy. We also reverse the order of incoming outputs, assign separate deterministic hash priorities to both sides, or prioritise stake accuracy over address continuity. All four rules maximise the number of links first.

Each range gives the observed minimum and maximum across the 12 reconstructions of the same ledger. These are descriptive comparisons. The target is a gain equal to the opening bet, and each percentage uses the streak count for the corresponding reconstruction.

| Chain | Strategy | Return | Finished ahead | Target with sufficient capital | Target with opening stake alone |
| --- | --- | ---: | ---: | ---: | ---: |
| BTC | Flat Betting | −2.64% to −2.25% | 42.96% to 43.71% | 33.66% to 34.87% | 26.18% to 27.60% |
| BTC | Martingale | −19.54% to −18.11% | 48.79% to 50.02% | 40.20% to 42.03% | 9.04% to 9.55% |
| BTC | D'Alembert | −21.32% to −19.03% | 39.21% to 39.68% | 34.76% to 35.65% | 9.43% to 10.10% |
| BCH | Flat Betting | 26.55% to 26.70% | 36.28% to 36.98% | 33.73% to 34.49% | 29.09% to 29.86% |
| BCH | Martingale | −15.47% to −14.97% | 36.66% to 39.04% | 35.71% to 38.24% | 6.72% to 7.55% |
| BCH | D'Alembert | −22.61% to −21.63% | 21.31% to 22.10% | 22.31% to 23.33% | 6.48% to 7.25% |

Both progressions had negative returns and fewer than half of their streaks reached the target in every reconstruction. With sufficient capital, Martingale reached the target more often than D'Alembert on each chain in all 12 comparisons. With the opening stake alone, D'Alembert led in all 12 BTC comparisons. On BCH, Martingale led in nine and D'Alembert in three.

The BTC Martingale share finishing ahead exceeded half in three of the 12 reconstructions. The identity of individual streaks also depended on how we resolved ties. In the BCH reference order, reversing incoming output priority retained exactly 12,216 of the original 25,451 D'Alembert histories (48.00%), although 57,429 of 60,256 bets (95.31%) stayed in the sample. Interchanging bets with identical stakes and outcomes can change a history without affecting its return.

## Earlier transaction and address benchmarks

The earlier analysis at commit `2014a4c` treated a transaction as one step, requiring a common stake and multiplier and, for the two progressions, a common outcome. It retained 1,175,458 streaks in reference order. It also considered two alternative transaction orders and separate histories for each betting address. The files under `strategy/` and the strategy audits in `qa/` describe these benchmarks. In particular, the address comparison keeps all qualifying histories at each address. These comparisons use different units and must be kept separate from the individual results.

## Next stakes and flows

For the next transaction we take the stake with the lowest betting output index. Where the numeric BCH game ID could be checked, the selected stakes agreed in all 47,715 complete transactions and all 4,527 eligible next-stake comparisons. Five transactions had a different first output but the same stake. The adjusted loss versus win difference changed from 11.79 to 11.78 percentage points on BTC and from 13.84 to 13.72 on BCH relative to the prior single-bet analysis. The BCH comparison also incorporates the ledger changes.

Figure 1 uses proportional allocation on both sides. The ranges below allow feasible allocations within each transaction, with variable fee attribution on the destination side. They measure dependence on the allocation method and have no sampling interpretation.

| Chain | Prior payouts as a share of stakes | Feasible range | Spent prizes returning to SatoshiDice after fees | Feasible range |
|---|---:|---:|---:|---:|
| BTC | 48.76% | 47.05% to 50.77% | 50.10% | 48.39% to 52.12% |
| BCH | 36.34% | 33.43% to 39.38% | 37.15% | 34.18% to 40.26% |

## Reading and checking the files

* `individual/` holds the main streak, payment, overlap, multiplier and bankroll results. Codes 1, 2 and 3 denote Flat Betting, Martingale and D'Alembert. The 34 targets use multiples of the opening bet. Zero denotes any strictly positive gain. For positive targets, equality suffices.
* `matching/` reports the original matcher under each of three transaction orders. The `reference-*-summary.csv` tables include all candidates and the exclusions for missing payments, no raise and unresolved raises. The files labelled `published` contain the earlier transaction benchmarks. In `recovery.csv` a streak touching a transaction with mixed multipliers need not change its own multiplier.
* `matching-variants/` includes the original matcher and all three alternatives. Use `comparison.csv` for the 72 summary rows, `targets.csv` for all 2,448 target rows, `membership.csv` for changes in links, bets and complete ordered streaks and `ambiguity.csv` for exposure to ties. A streak with a link in a tied pair need not change when the tie is broken differently.
* `strategy/` holds the earlier transaction and address benchmarks. The ordering audit includes interruptions. The BTC ambiguity table counts executed bets, grouped by player and block. The `historical/` directory contains still earlier diagnostics, including a partial address analysis restricted to simultaneous bets at different addresses.
* `qa/` holds ledger checks, multi-output tables and earlier transaction-level strategy diagnostics. `behaviour/` contains the next-stake comparison and population estimates. The BCH-unresolved files describe the second treatment of ten deposits.
* `flows/revised/` contains the denominator checks, allocation bounds and Figure 1 values. One coin equals 100,000,000 satoshis.
* Run `sha256sum -c results.sha256` from the extracted directory to verify the report and aggregate tables. The release excludes individual betting histories.
