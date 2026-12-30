# Verification of the roll records on 15 December 2026

This note describes the inputs and checks at this stage of reconstruction. See the [history overview](../README.md) for the order of the studies and the current tables.

The C++17 build completed without warnings. The saved Parquet contains 4,830,565 unique outpoints from all 27 addresses. One row outside the original candidate sources has no timestamp. We retained it as `missing_time`. The address, daily and coverage files all total 4,673,622 determinate flags, including 966 outside the attributable-return group.

| Attributable returns | Even transaction hashes | Odd transaction hashes | Total |
|---|---:|---:|---:|
| All | 2,414,517 | 2,414,095 | 4,828,612 |
| Independent wins | 1,053,152 | 1,051,610 | 2,104,762 |
| Independent losses | 1,283,416 | 1,284,478 | 2,567,894 |
| Conflicting first-hour flags | 35,441 | 35,728 | 71,169 |
| Previous day unavailable in first hour | 8 | 2 | 10 |
| Missing 4 June 2014 secret | 354 | 370 | 724 |
| From 20 June 2014 onwards | 42,146 | 41,907 | 84,053 |

## Why the eligible count changed

The initial check against the [previous audit](../btc-multiplier-audit/QA.md) failed by three records. Both earlier caches agree with the new computation on all **4,743,949** cached outpoints, including the previous-day flags where available. We checked dates, addresses and thresholds for each outpoint. The previous historical source ended at height 306727. Block 306729 still carried a timestamp of 19 June 2014 at 23:57:06 UTC. Three attributable returns in this block had a disclosed key despite the change of data source.

All three used threshold 32,768 and output index zero. Their rolls were 2,884 and 10,709 for wins and 36,298 for a loss. The [reconciliation](verify.hpp) checks the original count of 4,672,653 independent references and these three additions separately. The other 854 uncached rolls belong to rows outside the original sources. No original outcome was rewritten.

## Protocol transition

| UTC day | Hash parity | Both constructions determinate | Different flags | Only hash predicts win | Only indexed predicts win |
|---|---|---:|---:|---:|---:|
| 2 January 2013 | Even | 3,915 | 1,617 | 811 | 806 |
| 2 January 2013 | Odd | 3,845 | 1,597 | 801 | 796 |
| 3 January 2013 | Even | 4,615 | 1,820 | 934 | 886 |
| 3 January 2013 | Odd | 4,707 | 1,813 | 908 | 905 |

These counts identify payments for the separate settlement comparison. Cache agreement checks reproducibility because the earlier computation followed the same historical message rule. The [announcement](https://bitcointalk.org/index.php?topic=77870.msg1431284#msg1431284) supplies the transition time.
