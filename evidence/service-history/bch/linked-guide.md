# BCH game records and payments

This note describes the inputs and checks at this stage of reconstruction. See the [history overview](../README.md) for the order of the studies and the current tables.

Run [linked.cpp](linked.cpp) after the [linked audit](bch-multi-output-980113/README.md) finishes and reports success. The program reads its output, transaction and summary files, the earlier [BCH history](README.md) and the [separate reimbursement](../chain/reimbursements.csv). No network request or ledger write occurs here.

## Run

From `generated/btc-multiplier-audit` in the MSVC 14.44 x64 developer prompt, with the local DuckDB 1.5.5 DLL on the search path, run the following commands. The driver uses one DuckDB thread and a 1 GiB memory limit.

```bat
cl /nologo /O2 /fp:strict /EHsc /std:c++17 history\bch\linked.cpp /Fohistory\bch\linked.obj /Fehistory\bch\linked.exe duckdb.lib
history\bch\linked.exe
```

Check the exit status before using any output. The program writes the Parquet file before running its final checks. [Inputs](linked-input.sql) and [input checks](linked-checks.sql) reconcile all 55,120 transaction summaries and 2,756,803 matching output keys with the original inventory. The [tail check](linked-tail.sql) reads the [existing audit of physical payments](game-api/manifest.json). [Events](linked-events.sql) combines these records with the 1,748,141 single-target outputs. [Final checks and reports](linked-reports.sql) verify key counts, uniqueness of recorded game IDs, equality of amounts in integer satoshis and the two May 2020 examples.

## Read the results

* `linked-outpoints.parquet` has one row for each of the 4,504,944 BCH outpoints. Join on both `bet_txid` and `bet_vout`. The two source tables preserve the full original fields for every key. `disposition` and `ledger_win` retain the earlier ledger decision.
* `linked-totals.csv` counts prior games, linked executions and overlap. `both` means both datasets contain a consistent game. The linked audit also reads the archive and earlier caches. Check `api_matches` and `linked_source` to see whether the collected response included this outpoint. Reused responses count as API matches. An empty response can coexist with an archived game.
* `linked-coverage.csv` distinguishes replies, source combinations, conflicting records, processing status and unresolved excesses. The 409 previously recorded multi-target games enter the same reconciliation as new evidence. Conflicting identities or amounts remain unresolved. The original classification stays in `linked_class` alongside `linked_processed`. Only `recorded` games contribute to the combined execution totals.
* `linked-record-sources.csv` counts matching records and matching outpoints separately. `linked-prior-games.csv` keeps both sets of amounts and the two identifiers for every one of the 409 previous multi-target games. Check `recorded` separately from the earlier status, particularly when a refund is absent in the archived source.
* `linked-payouts.csv` compares the operator's regular payout with four rounding methods by address, regime and outcome. The prediction uses the amount played. Each outpoint has unit weight. The exercise reconstructs past games with later evidence and involves no sampling or extrapolation.
* `linked-physical.csv` covers the 346 multi-target deposits in 43 transactions from the earlier audit of blocks 961,315 through 980,113. The original query (`tail_game_audit.sql`) locates the spending transaction from the deposit outpoint. It checks claimed positive amounts against the player's script and the individual transaction outputs. The transaction counts in different status rows can overlap.
* `linked-exceptions.csv` lists unusual payment components and source conflicts. `reported_gap_sats` equals the deposit less the reported bet and reported refund, where supplied. For a record under review, a positive gap remains unexplained. The linked audit requires the reported bet plus refund to equal the deposit. Consequently, its processed records alone cannot identify cases of retained excess.

`attributable_sats` retains the earlier individual amount for single-target deposits. For multi-target deposits the separate tail audit identifies 130 uniquely matched payments totaling 16,306,238,989 satoshis, including a refund on one lost game. Another 178 spends sent nothing to the reported player script. The other 38 cases share 15 spending transactions in which a different game accounts for the entire return to that script. They retain the status `review_zero_claim_and_return` and the other game's `paid_bet_txid` and `paid_bet_vout`. Their own amounts stay null. This particular join contains no earlier individual chain transfers for multi-target deposits. The independent [chain comparison](../chain/proof-games.sql) traces them from the spending inputs. It also checks for shared outputs and conflicting claims. The operator's reported payout and refund are retained separately.

For a recorded game with no excess, the returned excess is zero even when an old archive omitted the refund field. An omitted archive field stays null in `reported_refund_sats` when the archive is the only source.

`unreturned_at_play_sats` measures excess outstanding at play. `remaining_after_reimbursement_sats` applies only where a subsequent transfer was linked to the outpoint. `prize_sats` records separately verified awards. The [October transactions](../chain/public-transfers.csv) can supply an announced transaction ID when a game is identified. The [address check](../qa/bch-prize-funding.csv) links the first output address in each transaction to prior wager inputs. The game identifiers remain unverified and the amounts stay outside the confirmed prize totals.
