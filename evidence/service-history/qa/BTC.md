# How the historical payments affect the BTC sample

This note describes the inputs and checks at this stage of reconstruction. See the [history overview](../README.md) for the order of the studies and the current tables.

15 December 2026. The [register](../register/btc-guide.md) describes the candidate rules. The chain census (`btc-outpoints.parquet`) contains one row for each of the 6,421,710 outputs to the 27 targets through block 762260. No ledger entry changed.

## Differences from earlier labels

The strongest correction concerns **169 losses**. The [169 deposits](btc-swept-losses.csv) totalled 810,032,138 satoshis (8.10032138 BTC). Their outputs were spent in [ten pooled transactions](btc-sweep-bridge.csv) in June 2017. None of the ten paid the putative wagers individually. Removing these records alone would reduce the original BTC sample from 4,798,048 to 4,797,879. That number is an intermediate count. Other uncertain cases and possible additions require separate decisions.

| Comparison with the earlier BTC label | Previously accepted outputs |
|---|---:|
| Same binary outcome from the direct return | 4,795,896 |
| Opposite binary outcome from the direct return | 47 |
| Principal returned in full or less a candidate deduction | 1,899 |
| More than one possible interpretation of the amount | 5 |
| Earlier amount attributed indirectly | 32 |
| Pooled into the June 2017 sweeps | 169 |
| Total | 4,798,048 |

The [comparison](btc-previously-accepted.csv) uses the complete set of candidate payment formulas. A binary match means that the direct amount fits only the winning family or only the losing family, with possible refunds set aside. A date-specific match and an independently reconstructed roll are additional checks. Neither an exact amount nor a roll alone establishes that the service accepted the wager.

Of the [47 opposite labels](btc-reversals.csv), 40 earlier losses have a winning amount and seven earlier wins have a losing amount. Of the 35 reversals involving previously unattributed payments, 23 have corroborating rolls and 12 lack a usable roll. Of the 12 remaining reversals, 11 have rolls supporting the original label and one lacks a roll. The review file (`btc-review.parquet`) identifies each case. The [full breakdown](btc-population-bridge.csv) includes earlier exclusions. For the 1,899 principal-like returns, 1,896 concern the game with threshold 64,000. The earlier ledger counted 1,852 as wins and 47 as losses. A principal-like amount alone does not establish a refund.

The [three-way comparison](btc-three-way.csv) separates agreement between two labels from agreement with the roll. Of the 4,795,896 returns consistent with the earlier label, 4,640,313 also agree with the reconstructed roll, 8,812 disagree and 146,771 lack a determinate roll. Even perfect agreement between two classifications based on the same payment would provide no independent evidence of the outcome.

## When individual settlements disappear

The [last directly linked wager](btc-last-direct.csv) sent 10,915,276 satoshis to the threshold 48,000 address. Its block timestamp is 4 June 2016, 03:31:02 UTC, at height 414702. The [settlement](https://mempool.space/tx/eba206ca240f29eb625cf4b6e8c73a7ee80726b612467565456c9f538c868572) paid 14,589,894 satoshis back to the first funding address at height 414707, 04:45:47 UTC. The amount fits BTC-10. Both discovery clocks are open at the endpoint and no roll is recoverable there.

Across all 27 addresses, later activity consists of [118 later deposits still unspent at the scan boundary and 1,044 deposits swept in 2017](btc-after-last.csv). The 1,044 include 325 single-target outputs and 719 in transactions paying several targets. Some had been deposited well before June 2016. An incoming transfer to a published address can occur long after the casino has stopped accepting wagers.

The [separate-payment search](../btc-settlement-end-20261215/separate-payment-candidates.csv) retains five exact-principal candidates. For example, a [player reported](https://bitcointalk.org/index.php?topic=77870.msg15132404#msg15132404) a deposit of 4,489,026 satoshis on 7 June 2016. On 16 June, a [separate transfer](../btc-settlement-end-20261215/13a966dd30e2a3d80b2b5260bf741fb6c084d5b6ab667c74b66e0bc218440ee4.json) returned precisely that amount to the sole funding address. The original deposit remained available until the sweep. A manual refund is plausible. The evidence leaves the sender's role and the purpose of that payment open. The endpoint applies to individual settlements observable under the specified linkage, without dating the shutdown of every version of SatoshiDice.

## What the archive missed

| Source of evidence | Distinct chain outputs | Direct returns | Binary amounts |
|---|---:|---:|---:|
| Original comparison excluding the 18 two-output totals | 4,828,594 | 4,828,560 | 4,796,602 |
| Earlier totals with two recipient outputs | 18 | 18 | 14 |
| Earlier cases with no attributed return | 139 | 139 | 137 |
| Other single-target outputs present in the archive and chain | 1,813 | 0 | 0 |
| Single-target outputs missing from the archive | 93,761 | 93,727 | 93,291 |
| Multiple target outputs | 1,497,385 | 1,482,779 | 1,466,361 |
| Total | 6,421,710 | 6,405,223 | 6,356,405 |

The [counts](btc-outpoint-counts.csv) separate the 18 disputed totals before including their individual returns. A single archival key has no matching chain target. It stays outside this census. The [archive investigation](archive.md) traces the missing deposits to the input records. It cannot establish why those records were omitted.

Of the 139 previously unattributed returns, 137 match the address marked by a 543,210-satoshi output and two match the first funding address. For the 18 two-output totals, selecting the unique direct recipient yields nine winning amounts, five losing amounts and four possible refunds. The [recipient map](btc-recipient-map.csv) resolves 88 numeric identifiers for 35 more cases. In 26 of the original 34 indirect cases, the archive repeats a first-input address while the chain parser represents that input with a numbered placeholder. No equivalence was assumed. Another unlinked case was absent from the archive.

## What the odds predict

The [original comparison](btc-holdout-totals.csv) remains fixed at 4,828,612 candidate returns. Even transaction hashes locate changes and odd hashes check them. With the wager clock, 2,397,692 held-out returns have an identified schedule and a comparable amount. The expanded binary64 calculation reproduces 2,397,611, exact rational flooring reproduces 2,366,918, and the algebraically simplified binary64 calculation reproduces 2,258,209. These describe agreement with observable amounts. They do not identify the operator's source code.

* **17 May 2012.** The settlement window includes 518 held-out returns in the original group. One at threshold 16 was untested. The [additional rule](btc-may-comparison.csv) reproduces all 517 comparable amounts and the original BTC-3 formula reproduces 353 of them. The 103 distinguishing wins support the multiplier 0.980/p. The 61 distinguishing losses support a separate change to a loss payment of 0.005 of the stake before deductions. The wager clock gives 503 of 507 against 345. At threshold 32,768 both gross rates give 1.96, so wins there cannot distinguish them.
* **Threshold 1.** All 122 comparable losses in the BTC-2 window still fit the earlier loss fraction, 268/65,536. The [exception table](btc-timing-exceptions.csv) covers the same 53 discovery and 69 check outputs under either clock. The contemporaneous rolls all predict losses.
* **Rounding.** In the original held-out set, 30,693 winning returns fell exactly one satoshi below the integer lower bound on the wager clock. Of these, 29,751 have corroborating rolls, 149 have conflicting rolls and 793 lack an independent roll. The [residuals](btc-winning-residuals.csv) retain threshold and regime. The expanded expression can truncate a value just below a whole satoshi.
* **Minimum returns.** A payment of 5,460 on a stake of 10,000 is more than half the stake. At threshold 64,000 under BTC-10, the candidate winning return after deduction is just 44 satoshis. The [observed 5,460](btc-direct-examples.csv) meets that lower bound and also equals the losing minimum. This example comes from a two-recipient transaction outside the earlier binary sample. No usable roll exists for it. Check play eligibility and the loss rule before using a lower bound to infer a win.
* **Published terms.** On the [14 October 2014 Classic page](https://web.archive.org/web/20141014051854id_/https://classic.satoshidice.com/), the text gave 5,430 satoshis when the deduction left zero or less. Two [payments consistent with the loss rule](btc-operator-examples.csv) returned 5,460, one with a remaining 1,500 and the other with a deficit of 5,000. We can verify both amounts. Neither game has a recoverable independent roll. A fallback for a nonpositive payment and a minimum on all losses are different rules.

The [paired comparison](btc-paired-clocks.csv) uses the same outputs on both clocks. Among 3,166,493 held-out direct returns with a binary amount and two single-rule assignments, both clocks reproduce 3,166,405, both fail on 70, only the wager clock fits six and only the spend clock fits 12. Only 32 of these paired assignments differ in regime. This gives little basis for imposing one clock at every boundary.

In the full [wager-clock comparison](btc-direct-arithmetic.csv), 6,344,852 direct binary amounts have a schedule. Only one of the 3,749,989 amounts matching the assigned loss rule reaches the winning lower bound. It is the two-recipient example above. By contrast, 65,510 of the 2,594,699 amounts matching the assigned winning rule fall one satoshi short of the integer calculation. These counts describe the arithmetic agreement of the candidate rules. The two sets of matching amounts exclude 164 payments inconsistent with the assigned schedule.

## Roll checks and their limits

Of [6,356,405 direct returns with a binary amount](btc-outpoint-counts.csv), 6,184,837 have a determinate independent roll. Of these, 6,169,548 agree and 15,289 disagree. The conflict file (`btc-disagreements.parquet`) preserves both flags. The older archive comparison includes 32 additional indirect agreements, so the [direct-return report](btc-day-hour.csv) is the appropriate denominator here.

The hourly table covers 6,273,786 observations in the protocol period. A further 82,619 binary amounts outside that window remain in the full denominator. The first UTC hour is exceptional. When daily keys predict different flags, the reference is withheld. This affects 88,265 directly linked outcomes in that hour. At 01:00 to 01:59 UTC the preceding key agrees with the amount for 3,049 of 3,084 conflicts. Across all hours it agrees in 13,709 of 15,289 conflicts. The comparison is descriptive. Selecting the date after inspecting the payment would make the validation circular.

Before 3 January 2013, outputs of a transaction share a roll. Across 130,791 such [transactions with several comparable outputs](btc-transaction-agreement.csv), no payment-derived win occurred at a threshold at or below another losing threshold in the same transaction. The indexed protocol thereafter allows different rolls per output. Counts of outputs cannot be treated as counts of independent trials. The odd-hash check holds out transactions within the same historical periods.

## Does the date of settlement explain conflicting rolls?

All 11 [reversals in which the roll supports the previous label](btc-reversal-dates.csv) involve threshold 64,000, and all 11 settled on the following UTC date. Applying the same roll calculation to the date of the spending block supports the payment on nine. The first-hour ambiguity rule withholds the other two. This observation was made after examining the conflicting cases.

We therefore [compared both dates across the entire population](btc-date-pairs.csv). Of 38,181 payments for which the block dates differ, 31,252 yield determinate flags on both dates. In this group, both agree with 26,702 payments, only the wager date agrees with 3,208, only the settlement date agrees with 1,330 and neither agrees with 12. Among the 15,483 comparable odd-hash outputs, only the wager date agrees in 1,611 cases and only the settlement date in 666.

The two dates are the timestamps of blocks. They do not tell us when the casino first saw a zero-confirmation bet. Switching every roll to the settlement date would introduce more disagreements than it removes in this comparison. The wager-date reference stays fixed. The [conflict counts](btc-conflict-dates.csv) keep the days apart, including payments for which the settlement date has no determinate flag.
