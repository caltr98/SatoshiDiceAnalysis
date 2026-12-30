# Bitcoin rule register

[btc-rules.csv](btc-rules.csv) contains 1,754 evidence records for 27 Bitcoin targets. The [combined register](historical-rules.csv) includes these records, 330 records from the [BCH register](bch-rules.csv) and 38 additional observations. See the [BCH guide](bch-guide.md) for the scope of the initial collection.

A row records a candidate calculation, a statement or an observation. A single payment can support several rows. Count wagers by chain, transaction hash and output number in the underlying payment data.

## Reading the 23 fields

Import the columns as text to preserve the logged precision of published multipliers and dates. Amounts are in satoshis. Empty fields denote missing or inapplicable values. Local sources are relative to this directory. The `rule_id` is unique across chains.

| Evidence status | Interpretation |
|---|---|
| `documented` | An operator statement or archived display. The date may refer only to a capture. |
| `observed` | A recorded payment, a reported display or the range of observations in a group. |
| `inferred` | A change bracket or a height assignment supported by surrounding blocks. |
| `unresolved` | A candidate calculation, a conflicting observation or missing evidence. |

Read `time_basis` before using any date or height. A first and last observation can enclose gaps, mixed blocks and other rates. The `deposit_to_spend` endpoints describe two events for one outpoint. The `commitment_dates` records describe the archived list. For `forum_display`, the note preserves the posting clock shown to a logged-out reader. The UTC fields stay empty because the offset is unverified. Only `announced_effective` gives the explicit protocol change time. A date without a time has day precision.

## Multipliers and timing

The 297 `payout_candidate` rows apply eleven formulas to each of the 27 thresholds. They are undated. A candidate for a threshold supplies a calculation even if that game was unavailable at the time. For threshold T let p = T/65536. The decimal `effective_multiplier` is for display. The note gives its exact rational form. Use the [arithmetic code](../payouts/formula.hpp) and [additional comparison](../payouts/additional.cpp) to reproduce satoshi amounts. Binary64 operation order can affect truncation.

| Candidate | Gross multiplier | Loss fraction | Deduction | Minimum loss return |
|---|---|---|---:|---:|
| BTC-1 | 65000/T | 268/65536 | 0 | 1 |
| BTC-2 | 0.990/p | 0.005 | 0 | 1 |
| BTC-3 | 0.010 + 0.975/p | 0.010 | 50,000 | 1 |
| BTC-3a | 0.980/p | 0.005 | 50,000 | 1 |
| BTC-4 | 0.005 + 0.980/p | 0.005 | 50,000 | 1 |
| BTC-5 | 0.005 + 0.965/p | 0.005 | 50,000 | 1 |
| BTC-6 | 0.005 + 0.976/p | 0.005 | 50,000 | 1 |
| BTC-7 | 0.005 + 0.976/p | 0.005 | 0 | 1 |
| BTC-8 | 0.005 + 0.976/p | 0.005 | 0 | 5,430 |
| BTC-9 | 0.005 + 0.976/p | 0.005 | 0 | 5,460 |
| BTC-10 | 0.005 + 0.976/p | 0.005 | 10,000 | 5,460 |

For T = 1, all candidates use a 64,000× winning prize. The game with T = 64,000 has very different odds. For example, BTC-6 gives a gross multiplier of 1.004424. A stake of 1,000,000 then yields a winning return of 954,424 after the deduction. During the reported 3% period, all 81 observations at this address on days strictly between the two [edge announcements](../limits/report_checks.csv) returned the principal. The operator [reported temporary removal](https://bitcointalk.org/index.php?topic=77870.msg1004444#msg1004444).

The [block table](btc-blocks.parquet) identifies a rule by `time_source` and `height`. Use the wager height for `wager` and the settlement height for `spend`. Only even transaction hashes contributed to the assignments. The [markers](btc-markers.csv) record payments that distinguish rates or loss floors. The [runs](btc-runs.csv) follow the sequence of informative blocks for each clock and partition. Each run can include gaps. The original comparison contains 4,828,612 attributable returns, including 2,414,095 reserved for checking.

* An `observed` assignment has consistent identifying evidence at that height. A `bracketed` assignment uses matching evidence on both sides. The later observation makes this a retrospective calculation.
* The 64 `unresolved_block` rows comprise 27 wager heights and 37 spend heights. They include conflicting rates, uncertain transitions, open ends and heights where only the common BTC-7/8/9 gross rate and deduction are supported. The marker `below 5430` records an amount below both later floors. It cannot establish the one-satoshi minimum on its own.
* There were 91,881 distinguishing 5,430-satoshi returns in the original comparison. Wager blocks 235165 and 235167 also contain lower returns. Wager block 242461 contains both 5,430 and 5,460. A 5,430-satoshi return is still present in check block 242462. The [mixed-block counts](btc-mixed.csv) preserve both partitions.

### The published fallback and the observed minimum

The operator's Transaction Fees paragraph gave a fallback amount **only when the deduction left zero or less**. A minimum return also raises small positive payments. The [capture records](register-rules-captures.sql) preserve this distinction. The six `published_fallback` rows give the conditional value in the note and leave `minimum_return_sats` empty. Both UTC endpoints give the capture time. No activation date is assigned.

| Operator page | Posted deduction in satoshis | Posted fallback in satoshis |
|---|---:|---:|
| [11 May](https://web.archive.org/web/20130511025154id_/http://satoshidice.com/) and [15 May 2013](https://web.archive.org/web/20130515120944id_/http://www.satoshidice.com/) | 50,000 | 1 |
| [27 May](https://web.archive.org/web/20130527063225id_/http://satoshidice.com/), [18 June](https://web.archive.org/web/20130618203838id_/http://satoshidice.com/) and [27 June 2013](https://web.archive.org/web/20130627110730id_/http://satoshidice.com/) | 50,000 | 5,430 |
| [14 October 2014](https://web.archive.org/web/20141014051854id_/https://classic.satoshidice.com/) | 10,000 | 5,430 |

All six pages describe a gross loss return of 0.005 times the stake. The 11 and 15 May pages still show one satoshi after 5,430-satoshi payments appeared on 8 May. The 27 June page still shows 5,430 after 5,460 appeared on 20 June. The deduction printed in the 2013 captures also differs from the zero deduction in the payment reconstruction for these dates. The [8 May upgrade notice](https://bitcointalk.org/index.php?topic=77870.msg2074517#msg2074517) gives no amount or purpose. [Gregory Maxwell's 9 May comment](https://mirror.b10c.me/bitcoin-bitcoin/2577/#issuecomment-17650803) places SatoshiDice's smallest outputs at the boundary under discussion. This contemporary observation supports a possible connection to Bitcoin's dust policy. The operator's motive remains unknown.

On the [14 October Classic page](https://web.archive.org/web/20141014051854id_/https://classic.satoshidice.com/), four losses in the game table returned 5,460 satoshis each. Two examples illustrate why the wording matters.

* A [0.023 BTC wager](https://mempool.space/tx/211230249ac0354a0304c17669b191fcfd7d2781f0ef58f308ebd5e404acb2a0) on a roll below 32,000 drew 61,816. The displayed calculation leaves 2,300,000 × 0.005 − 10,000 = 1,500 satoshis. The stated fallback would never apply to this positive remainder. The [return](https://mempool.space/tx/c787bc844d6093b94a3210576a8edbbe6cd2696535ea3d736ea4d0a748c77a2b) was 5,460.
* A [0.01 BTC wager](https://mempool.space/tx/694d5eee52d3301525e72441693956c2e44f2440f4d1e7e8994047b71fb99b3e) on a roll below 1,500 drew 29,468. The calculation leaves −5,000 satoshis and triggers the published 5,430-satoshi fallback. The [return](https://mempool.space/tx/862858890aca3acc7c42d6cd3f320e2f5c3803c9a5d398e1da5431ee112ef3c1) was again 5,460.

The four `published_loss` rows transcribe the time printed in the table, both transaction identifiers, stake, threshold, roll and returned amount. They use the capture time for the UTC fields. The comparison truncates fractional satoshis.

### Two checks that affect interpretation

The [17 May 2012 statement](https://bitcointalk.org/index.php?topic=77870.msg906438#msg906438) and the [later loss rule](https://bitcointalk.org/index.php?topic=77870.msg920145#msg920145) differ. The timing calculation substitutes BTC-3a for BTC-3 while retaining the original comparison. At T = 32768 both winning multipliers are 1.96. A winning return there cannot distinguish them. At T = 32000 a stake of 1,000,000 gives net returns of 1,957,040 under BTC-3a and 1,956,800 under BTC-3.

| Original comparison, odd hashes in BTC-3a blocks | Tested | BTC-3a matches | BTC-3 matches | Neither |
|---|---:|---:|---:|---:|
| Wager height | 507 | 503 | 345 | 4 |
| Spend height | 517 | 517 | 353 | 0 |

The [May comparison](../qa/btc-may-comparison.csv) keeps both clocks and all groups separate. Each formula is tested on the same payments within a row. The clocks can select different groups. All four misses on the wager clock belong to block 180505. The discovery and check samples each contribute to the description, while only the discovery sample selects block assignments.

At T = 1, **all 122 comparable payments assigned to BTC-2** returned the truncated BTC-1 loss amount. For instance, a stake of 100,000 returned 408 satoshis, where BTC-2 predicts 500. The [exception keys](../qa/btc-timing-exceptions.csv) coincide under both clocks. There are 117 original observations and five multiple-target outputs, with 53 discovery and 69 check observations. All 122 independent rolls indicate losses. The [threshold totals](../qa/btc-extreme-thresholds.csv) retain principal-like amounts separately. The discrepancy remains recorded against BTC-2.

## Limits, rolls and final returns

The [37 menu observations](../limits/snapshots.csv) include all 27 addresses at the January 2013 capture and ten player reports. Two reported maxima are negative. Those values describe anomalous displays and remain unresolved. The [stake analysis](../limits/QA.md) gives the minimum-change evidence and the principal comparisons. A direct payment matching principal or principal less a deduction is only a possible refund.

The [operator](https://bitcointalk.org/index.php?topic=77870.msg1431284#msg1431284) dated the change from the transaction hash to `txid:vout` to 3 January 2013 at 00:00 GMT. On 2 January all 3,213 distinguishing results favoured the hash alone. On 3 January 3,613 of 3,630 favoured the indexed message. The [roll checks](../protocol/README.md) withhold conflicting outcomes around midnight. All 793 disclosed secrets matched their commitments. The entry for 4 June 2014 is missing. From 20 June 2014 the archived paired commitments lack corresponding plaintext pairs.

The [chain census](../chain/all-address-coverage.csv) covers 6,421,710 outputs through height 762260. The 68 [endpoint records](../qa/btc-last-direct.csv) preserve ties at the latest deposit or spend height per address. Of those, 49 are principal-like. The last linked payment overall sent 10,915,276 satoshis to T = 48000 in block 414702. Its [return](https://mempool.space/tx/eba206ca240f29eb625cf4b6e8c73a7ee80726b612467565456c9f538c868572) paid 14,589,894 in block 414707 on 4 June 2016. The amount matches BTC-10, but both timing assignments are open and the roll is unavailable. The exact shutdown time is unknown. The ten June 2017 sweeps combined 1,044 betting outputs without individual settlement evidence.

## Reproduction and checks

Use MSVC 14.44 x64 in `generated/btc-multiplier-audit` with the audit directory on the DLL search path. The entry point uses DuckDB 1.5.5, one thread and 256 MiB. It reads the local summaries, the block table and the cached BCH register.

```bat
cl.exe /nologo /std:c++17 /EHsc /O2 /fp:strict /W4 /utf-8 /permissive- history\register\register-rules.cpp duckdb.lib /Fo:history\register\register-rules.obj /Fe:history\register\register-rules.exe
history\register\register-rules.exe
```

[register-rules.cpp](register-rules.cpp) checks address coverage, candidate values, both clock populations, marker and run counts, the 122 exception keys, the May comparisons and the final heights. The [capture query](register-rules-captures.sql) uses the recorded pages without any network requests. It checks the four losing rows and the two cases above. The [export checks](register-rules-export.sql) compare every CSV field after reimport. All 2,084 IDs in the initial export were unique, and all 25 distinct local source paths resolved. Adding the ten capture records preserved every earlier CSV line.

The digests below refer to the current CSV files in Git, with LF line endings.

| File | SHA-256 |
|---|---|
| [btc-rules.csv](btc-rules.csv) | `9ede631450a457a4845394dfb38c7cf4dc87f7c97b5daf73d59c1baa555d546b` |
| [historical-rules.csv](historical-rules.csv) | `fe021a752335162ef0adc22c75619408b3067cd58a2e77b0d672d1fd62e73518` |
