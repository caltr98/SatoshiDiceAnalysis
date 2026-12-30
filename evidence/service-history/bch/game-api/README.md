# BCH tail game evidence

This note describes the inputs and checks at this stage of reconstruction. See the [history overview](../../README.md) for the order of the studies and the current tables.

The capture covers outputs to the 11 registered SatoshiDice addresses from block 961315 through 980113. The source tip is 980118. Each input partition must match its local acquisition receipt before its deposit inventory can enter the audit.

`manifest.json` records the contiguous range with completed game requests and physical checks. Its `status` reaches `complete` after all 19 partitions. The two Parquet file hashes in `files` identify the original run. A partial manifest can change when a later block contains a spend or a separate payment.

| File | Contents |
|---|---|
| `deposits/transactions_*.json` | On-chain deposit transaction, output index, script's registered address, value in satoshis, height and position. |
| `responses/<txid>.json` | One cached request per deposit transaction, including all returned games. Live captures contain the original JSON body and its SHA-256. A request failure has an explicit error record. |
| `partitions/transactions_*.json` | Inventory SHA-256, deposit outpoint count, distinct request count and completion time. |
| `game-outpoints.parquet` | A row per deposit outpoint. Includes stake and refund reconciliation, comparison of the reported roll with the address threshold, standard-payout diagnostics, and seed commitment checks when both values are present. |
| `game-payout-outpoints.parquet` | The ordinary spender and the exact payment vout, block, amount and confirmations when the source identifies them. |

`exact_direct` and `exact_separate` require one identifiable payment output to the reported player's script and the exact claimed return, including any refund. Competing claims to the same output require review. `confirmed_ordinary_zero_return` requires a validated losing game, zero claimed return and an ordinary spend with zero paid to the reported player. A winning game can receive a separate payment. Allocation and actor eligibility for the analysis remain in the final wager-ledger workflow.

The seed check compares SHA-256 of the published seed bytes with the published commitment. The roll check compares the reported roll with the registered winning threshold. The [collection manifest](manifest.json) records the source coverage and digests.
