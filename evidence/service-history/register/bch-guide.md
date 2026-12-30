# BCH rule register

[bch-rules.csv](bch-rules.csv) contains 330 evidence records. The unit is a component of a rule, an observation or a change bracket. One game can supply evidence about both a cap and a refund. Use the outpoint data (`bch-outpoints.parquet`) to count deposits or games. The register covers the cached sources available to the [local BCH reconstruction](../bch/README.md). The linked API collection is separate.

## Correction to the October 2025 campaign

For record bch-notice-65896829 the [operator](https://bitcointalk.org/index.php?topic=5551174.msg65896829#msg65896829) specified the address from which the player sent the bet. The initial register said “betting addresses”. The [combined register](historical-rules.csv) corrects the destination to the player’s funding address. This is the only changed field among the 330 original records. The combined register also includes 34 comparisons for transactions with multiple betting outputs, two promotion claims, one reimbursement candidate and one separate payout.

## Reading the evidence

The 23 columns use the shared register header. Read them as text. Amounts are in satoshis. Empty fields denote unknown or inapplicable values. UTC timestamps retain the precision of the capture. A date without a time has day precision. A source is either a URL or a path relative to this directory. The [notices](../bch/bch-notices.csv) preserve forum authors, links and edits. The [menus](../bch/bch-menu.csv) identify each capture by its timestamp, address and SHA-256 digest.

| Status | Meaning |
|---|---|
| `documented` | Terms in a menu, archived rule text or operator notice |
| `observed` | Recorded games, payments and observation boundaries |
| `inferred` | Reconstructed height assignments and intervals containing a change |
| `unresolved` | Missing early limits, conflicting amount fields or competing thresholds |

### Rules and outpoint precedence

First match `bet_txid` and `bet_vout` in [bch-overrides.csv](../bch/bch-overrides.csv). The `keyed_overrides` record points to 912 exact assignments, of which 141 differ from the address rule. Its heights give the extent of those keys. Apply it only on an exact key match. Two `bounded_key` records at blocks 578,483 and 578,497 retain alternative regimes and thresholds. Leave their assignment open.

For the remaining keys, use the 44 `game_rule` rows, four per address. The `block_range` endpoints are inclusive within blocks 478,559 through 980,113. The source [epoch table](../bch/bch-epochs.csv) supplies an exclusive upper bound. The register subtracts one from that endpoint and clips at the study boundaries. These heights describe the inherited reconstruction. The first target payment occurs in block 485,147.

The three `transition_bracket` records give the last observation under the preceding menu and the first under the following menu. The first change was observed on 6 February 2019, between blocks 568,537 and 568,542. The second occurred within block 578,470. Games 549130 and 549131 are 15 seconds apart on the service clock, so the block has no single height rule. The third change is bracketed by games 5655540 and 5655656 on 20 July 2021. See [bch-transitions.csv](../bch/bch-transitions.csv).

For threshold T, the win condition is roll less than T and the probability is T/65536. The reconstructed multiplier appears under `effective_multiplier`. The 143 menu snapshots carry `advertised_multiplier`. The three roll protocol entries preserve dated descriptions of seed disclosure, roll generation and first processing.

The 44 `games_in_regime` rows summarize [operator payout comparisons](../bch/bch-payouts.csv) by address and regime. The corresponding rule ID is the same without the final `-payments`. A zero loss rate and zero minimum return mean every cached loss in that group had zero ordinary payout. A zero payout deduction records exact matches to the floored amount without a deduction. The note gives matches and denominators. Unsupported values stay blank. Of 6,440 cached wins, 31 at 1.05× exceed the prediction. Refunds and separate awards are excluded from this calculation.

### Limits, refunds and prizes

The 13 complete captures each cover eleven addresses. Identical endpoints for `snapshot`, `operator_notice`, `observation_date` and `game_time` identify a single observation. The `before_first_snapshot` records mark the absence of earlier complete numeric limits. A successful small wager, such as game 138258, cannot establish the exact minimum.

Each `limit_bracket` starts with the earlier value observed at the first timestamp. The numeric field gives the changed value observed by the second timestamp. A change occurred after the first observation and by the second. The register leaves intervening games unassigned to a limit. All eleven minima fell from 1,000,000 to 100,000 satoshis between the 24 March and 24 June 2020 captures. All eleven maxima also fell by a factor of ten. For two addresses the 750,000,000-satoshi cap was already observed in May. Game 946144 provides the 14 May bound for 1.33× and game 982652 the 29 May bound for 1.5×. The other nine maximum brackets end with the June capture.

The eight `observed_cap` rows use the played value in valid games explicitly flagged above maximum. The corresponding `excess_return` rows give the ordinary payout and refund at play. Ten minimum errors and six archive conflicts remain separate in `limit_exception`. The [exception table](../bch/bch-exceptions.csv) identifies the underlying outputs.

The 2017 rules describe excess returns on wins. On 3 June 2020 the operator announced automatic returns on either outcome. The announcement gives no activation block. Game 946144 lost with no refund at play. The [later reimbursement](../chain/reimbursements.csv) of 2,698,000,000 satoshis left 799,768 of the excess unaccounted for. Its `payment_block` is the reimbursement height. The eleven `award_block` records likewise identify the separate prize heights. Their notes give the original game times. The October campaign has notices without individually identified prize outputs.

## Build and checks

From `generated/btc-multiplier-audit` in the MSVC 14.44 x64 environment, with the audit directory on the process DLL search path, use the following build and entry point.

```bat
cl /nologo /O2 /fp:strict /EHsc /std:c++17 history\register\bch.cpp /Fohistory\register\bch.obj /Fehistory\register\bch.exe duckdb.lib
history\register\bch.exe
```

[bch.cpp](bch.cpp) runs the [regime](bch-regimes.sql), [limit](bch-limits.sql), [event](bch-events.sql) and [export](bch-export.sql) queries on cached CSVs using DuckDB 1.5.5, one thread and a 256 MiB budget. The checks passed for address coverage, component counts, override keys, endpoint order, height bounds, independent policy fields and unique rule IDs after CSV import. All local source paths resolve.

The CSV SHA-256 digest is `c00ea7ca05fc77984e40de64bd613f7e6a691340d1fb68a947a7409c7418a490`.
