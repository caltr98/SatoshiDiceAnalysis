# BCH reconstruction checks, 15 December 2026

This note describes the inputs and checks at this stage of reconstruction. See the [history overview](../README.md) for the order of the studies and the current tables.

The local cache reconstruction passed the [automated checks](checks.sql). The [linked collection](linked-guide.md) provides the subsequent comparison. The unresolved payment and outcome differences below remain in the private data. No experimental ledger was changed.

## Population

The 4,504,944 unique transaction hash and output index pairs match the source reconciliation on height, address, amount and disposition. Every row has both key fields, block height, UTC time, address, sent amount and multiplier. Sent amounts range from 546 through 10,000,000,000 satoshis. The first and last observed target outputs occurred in blocks 485,147 and 980,093 within the approved window. The [daily](bch-daily.csv), [period](bch-periods.csv) and [coverage](bch-coverage.csv) reports agree on the row count, 25,933,848,013,673 satoshis sent and 905,670,299,884 satoshis known to have been played.

| Prior disposition | Outputs | Recorded games |
|---|---:|---:|
| Accepted | 1,743,861 | 24,378 |
| Below documented minimum | 3,167 | 0 |
| Partial return or refund | 891 | 4 |
| Unresolved batch | 159 | 16 |
| Unspent | 52 | 52 |
| User-confirmed exception | 11 | 1 |
| Multiple target outputs | 2,756,803 | 409 |
| Total | 4,504,944 | 24,860 |

The 1,748,141 single-target outputs include 636,143 accepted wins and 1,107,718 accepted losses. The remaining 4,280 retain their previous exclusions. Each of the 17,651 tail API observations matched a key. All 17,641 observations marked validated agree on game ID, bet, payout, refund, win and roll.

## Games, regimes and exceptions

There are 24,876 matched game IDs. No duplicate game IDs, contradictory cache copies or clock conflicts were found. Four captured game log entries have no matching outpoint, IDs 9,367,552 through 9,367,555. [Source counts](bch-sources.csv) include repeated observations and overlap across caches.

| Game status | Outputs | Interpretation |
|---|---:|---|
| `recorded` | 24,860 | Valid game record, including 961 with no refund field and no excess |
| `reported_error` | 10 | All reported a bet below the allowed minimum |
| `amount_conflict` | 6 | Archived bet below the sent amount, `overmax=false` and refund absent |
| `empty_response` | 174 | Cached empty game array |
| `missing_index` | 95 | Transaction returned, output index absent |
| `no_cached_game` | 4,479,799 | No cached game or matched request status |

All 24,876 available operator thresholds agree with the assigned rule. The 13 menu captures cover all eleven addresses. The three transition brackets are 568,537 to 568,542, the mixed block 578,470, and 697,086 to 697,088. Of the 912 exact event overrides, 141 differ from the address rule. At the mixed block, 46 accepted games used the preceding menu, 36 accepted games used the following menu and three excluded games reported errors under the following menu. All 85 match individual override IDs. Blocks 578,483 and 578,497 each contain one unresolved event with two candidate thresholds.

Four archived wins disagree with the ledger loss label. Games 2,355, 424,089 and 424,100 have positive reported payments and zero attributable returns. Game 2,355 also has a different claimed payout transaction. Game 493,666 belongs to a shared settlement. Across the cache, 18,711 of 18,714 individual amount comparisons agree and 6,268 of 6,269 available transaction ID comparisons agree. The previous settlement linkage identifies 1,708 separate payments. Of 41,459 wallet and settlement batches, 1,928 agree, 14 show positive chain returns against zero known ordinary payments and 39,517 lack complete evidence.

## Above-maximum payments and prizes

Eight recorded games explicitly flagged an excess. They account for 4,310,136,028 excess satoshis and 1,611,336,260 refunded at play.

* On 14 May 2020, game 946144 lost. The player sent 3,448,799,768 satoshis. The service played 750,000,000 and reported zero payout and refund. The [June 3 notice](https://www.reddit.com/r/btc/comments/gw4ryd/) reports a separate payment. Its transaction is absent from the local wager, spend, separate payment and game links. The [chain record](../chain/reimbursements.csv) matches the game ID, deposit outpoint and announced transaction. Output 1 at block 638,047 paid the original first input address 2,698,000,000 satoshis on 3 June at 22:53:16 UTC. Subtracting that transfer from 2,698,799,768 leaves 799,768 satoshis unaccounted for. The cause of the difference is unknown.
* On 29 May 2020, game 982652 won. A deposit of 2,000,000,000 funded play of 750,000,000. The 1,125,000,000 payout and 1,250,000,000 refund sum to the observed 2,375,000,000 satoshis. Both May games applied a 7.5 BCH cap before the June snapshot. The operator announced automatic excess returns on either outcome on 3 June without specifying an activation block.
* The six later capped games, one win in 2025 and five losses in 2026, record full excess refunds. Four losses have individually matching returns. The win belongs to a batch and one loss has multiple target outputs. The six other archived amount conflicts remain outside these eight cases. In games 414392, 708405, 7040634 and 8513482, the transfer equals the reported payout plus the difference between sent and reported stake. In games 710093 and 710198 it equals the reported payout alone.
* The July and August 2025 campaign has eleven distinct award transactions of 2,000,000 satoshis each. Seven winners and four losers received 22,000,000 in total. The game records, award heights and transaction IDs are in [exceptions](bch-exceptions.csv). The October announcement supplies no equivalent list of individually matched awards.

## Payout arithmetic

| Comparison | Games | Exact floor | Nearest | Ceiling | Double truncation |
|---|---:|---:|---:|---:|---:|
| Operator wins | 6,440 | 6,409 | 6,089 | 5,730 | 6,409 |
| Operator losses | 18,420 | 18,420 | 18,420 | 18,420 | 18,420 |
| Gross transfers, ledger wins | 618,939 | 618,444 | 559,827 | 515,187 | 618,444 |
| Gross transfers, ledger losses | 866,215 | 866,215 | 866,215 | 866,215 | 866,215 |

All 31 operator discrepancies are 2026 wins at threshold 60,541 and multiplier 1.05. Each reported zero refund. The payout exceeded the floor by an integer multiple of the stake ranging from 4 to 19 in 27 games and by 100 satoshis in four games. All 31 transaction IDs match, as do the 30 individually attributable transfers. One is batched. The extra amounts have no identified cause in the cache. An additional 495 gross transfers disagree with all four arithmetic variants. The [exception table](bch-exceptions.csv) has 565 unique keys and includes all 526 residuals.

## Reproducibility

The eight inherited address shards retained their SHA-256 values. One thread with 256 MiB completed two more and ran out of memory on the final address. The final shard, merge and checks used one thread and a 1 GiB DuckDB limit. The initial population check identified the missing mixed block. Its height lies outside the epoch intervals. Applying the event overrides with a left join restores the 85 rows. Restricting that separate scan to the verified height avoided a full join exceeding the memory budget. [Twelve shards](shards.sha256) sum to 4,504,944 rows. The [input hashes](input-checksums.sha256) cover 34 source files. [Output hashes](output-checksums.sha256) cover the merged file, reports and module source.
