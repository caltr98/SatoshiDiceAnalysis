# Verification record, 15 December 2026

This note describes the inputs and checks at this stage of reconstruction. See the [history overview](../README.md) for the order of the studies and the current tables.

The following checks refer to the original diagnostic run and chronology.

## Inputs and coverage

* Recomputed all 17 SHA-256 hashes (`input-checksums.sha256`) and matched every entry. The January 2013 menu matched all 27 addresses, thresholds and displayed multipliers in the two local catalogs. Only threshold 1 carried the exceptional 1.844% edge.
* An initial metadata check found too few integer digits when parsing the 500 BTC upper limit in satoshis. Decimal parsing was widened before successful ingestion. No stake was clipped. The staged data have 4,830,565 unique outpoints. The two address sources share 32,631 raw keys with agreeing stakes. None were already admitted by the historical source. They enter only once through the extension.
* Original accepted 4,798,048, including 2,167,734 wins and 2,630,314 losses. The 31,589 prior exclusions comprise 29,840 refunds, 1,083 unresolved later high-probability bets, five missing secrets and 661 unspent outputs. All earlier accepted amounts, linked transactions, heights, timestamps and prior labels reconcile to the source records.
* Of 928 outpoints outside the earlier sources, 855 are historical and 73 belong to the extension. These are kept in the output. The original source includes 225 swept outpoints, 661 unspent outputs and 139 payments without a positive attributed return. The resulting 4,828,612 individual returns comprise 4,744,556 historical and 84,056 later observations.
* The 10 consolidation transactions spend 1,044 verified inputs. Of the 323 swept single-target records, 98 were outside the source population, 56 were previously excluded and 169 had been treated as losses. Of those losses, 84 payments preceded the final supported wager and 85 followed it. No previous win was removed by this correction.
* The latest supported wager and settlement have identifiers in the [endpoint report](../btc-settlement-end-20261215/README.md). With a stake of 10,915,276 satoshis at threshold 48,000, the displayed multiplier gives 14,604,639 after flooring. The conditional calculation gives 14,599,894. Subtracting 10,000 reproduces the observed return of 14,589,894.
* On the menu capture date, 37 of 12,697 single-target records are outside the printed limits, including 30 of the 12,690 eligible on that date. These counts do not identify invalid wagers. Limits varied within the history. No exclusion uses the snapshot as a universal rule.

## Independent read-back checks

The x64 [quality checker](quality.cpp) passed all five groups on the saved files.

| Check | Result |
|---|---|
| Population, linkage and independent rolls | All outpoints unique. No two eligible payments shared a payout transaction. Every reference satisfied the date rule. |
| Exclusions and endpoint | Exact multiset agreement on keys, candidate status and prior exclusion. 182,709 rows, of which 181,902 withheld and 807 previously excluded but now binary candidates. |
| Arithmetic | Independent 128-bit integer expressions verified floor, nearest, ceiling and half ties for the displayed, conditional and loss amounts. Six floor masks and their union matched the C++ results. |
| Reports | All 27 address rows reconcile. All 18 variants account for every eligible record within every address, UTC month, source period and prior inclusion group. Satoshi totals and transition counts agree. |
| Validation | Each of 41 total rows agrees with the sum of its address rows. All 1,128 rows reconcile wins, losses, refunds and unresolved records. The same 4,503,185 binary decisions were compared with the half-stake rule. |

Unit checks covered a high-probability payment, the final ordinary settlement, ties, equality at the lower bound, a return one satoshi below it, a return over twice the bound, minimum payments, zero, refunds and ambiguous matches. A native vector check passed. The staged roll and two-day caches matched by key, threshold, date, address and block-day outcome.

## Limits that matter for interpretation

* The 138 positive-stake, previously accepted records with no attributed return comprise 117 historical and 21 later records. The audit leaves them unresolved. One more later zero return had already been excluded.
* In 37 eligible later cases the cluster return differs from the direct return. Nineteen have a positive cluster payment without a direct funding-address match. Eighteen have two recipient outputs included in the cluster total. The latter comprise 14 win candidates and four refund candidates. None of those 14 amounts exactly matches the conditional winning payment at the three deductions. Such sums can exceed an inclusive lower bound even when the recipient attribution is wrong.
* Of the individual returns, 71,169 have disagreeing first-hour roll days, ten lack the preceding day and 84,780 have no usable block-day secret. The remaining 4,672,653 independent reference outcomes include 4,650,975 previously accepted and 21,678 previously excluded. This comparison checks the saved roll evidence. It does not recompute missing secrets.
* The historical cases with no compatible match comprise 36,418 earlier wins, 111,565 earlier losses and one excluded refund. Of the losses, 91,881 paid 5,430 satoshis. The [event history](../announcements/README.md) records the other earlier payout patterns. No transition date was chosen by maximizing agreement with a reference roll.
* There were 1,083 previous exclusions for the later 1.004× game. Seven were swept and one had no identified return. Of the 1,075 eligible, the floor comparison gives 762 win candidates, 18 loss candidates, 171 refund candidates and 124 unresolved. No independent rolls are available for this set. These provisional classifications have not been added to the ledger.
* A conditional model match can coincide with a refund or occur by chance. The 307 rows in the validation file with no binary decision have no defined error rate. A blank exact-match field on the old ledger or half-stake comparator indicates a metric that does not apply.
* The six floor masks agree in 935,766 eligible cases. This includes agreement on no evidence. An outcome compatible with at least one schedule has weaker evidential support than one reproduced under a documented rule in force.

## Public evidence

The [map builder](../announcements/map.cpp) passed the two forum coverage checks, the source references, all twelve menu hashes, both menu comparisons, 15 linked public game payloads, two archived games and the 11 promotional transfers. Four of those 11 were attached to losses. The independent index check reproduced both saved TSV files byte for byte. The MSVC string literal limit required splitting the long source list at a line boundary. The final build passed. No source was truncated.

The two May 2020 above-maximum games and the July 2021 rule change are described in the [source guide](../announcements/README.md). The June reimbursement is supported by a public statement and the player's update. Its transaction output remains unverified. No prevalence estimate or BCH ledger change follows from these selected examples.
