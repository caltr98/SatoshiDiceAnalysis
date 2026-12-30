# BCH settlement history from cached games

This note describes the inputs and checks at this stage of reconstruction. See the [history overview](../README.md) for the order of the studies and the current tables.

The outpoint file (`bch-outpoints.parquet`) covers all 4,504,944 BCH outputs to the eleven games in the block range 478,559 through 980,113. It preserves the previous ledger's disposition. The cache supplies usable game records for 24,860 outputs. The linked API collection is a separate source for later reconciliation. This module makes no network requests.

## Reading the files

Use the [schema](bch-schema.csv) and join on both `bet_txid` and `bet_vout` within BCH. Values ending in `_sats` are integer satoshis. Times are UTC. The block date is the date of the deposit block. The operator clock appears separately as `game_time`.

| Files | Evidence and unit |
|---|---|
| [Menus](bch-menu.csv), [notices](bch-notices.csv) | Limits and rules at each capture, dated operator statements and community reports with source links |
| [Epochs](bch-epochs.csv), [transitions](bch-transitions.csv), [overrides](bch-overrides.csv) | Four regimes for each address, three observed transition brackets, and the 914 outputs requiring individual treatment |
| [Sources](bch-sources.csv), [unmatched games](bch-unmatched.csv) | Cache rows before consolidation and games with no corresponding outpoint |
| [Coverage](bch-coverage.csv), [periods](bch-periods.csv), [daily counts](bch-daily.csv) | Outpoints by evidence status, by address and regime, and by address and deposit date |
| [Payouts](bch-payouts.csv), [batches](bch-batches.csv) | Rounding comparisons by source and outcome, and shared payments counted once per wallet and settlement transaction |
| [Exceptions](bch-exceptions.csv) | Capped games, errors, discrepancies, including rounding residuals, and individually documented awards |
| [Reimbursement search](bch-reimbursement.csv), [separate chain evidence](../chain/reimbursements.csv) | Presence of the June 2020 transfer in the local wager files and its independently identified payment output |
| [Checks](QA.md), [totals](bch-qa.csv) | Reconciliations, limitations and exceptions |

## Definitions and assumptions

Each deposit outpoint has unit weight. Later settlements, wallet assignments and archived operator records provide retrospective evidence. There is no sampling or inference about the prevalence of a policy from the cache.

* **Deposit and play.** `sent_sats` is the output value. `reported_bet_sats` preserves the operator's figure. `played_sats` is populated for `recorded` games with coherent outcome and amount fields. Inconsistencies between those fields and the previous ledger remain visible. Missing game data leave the stake in play unknown. The cache combines historical official games, the ambiguous transaction cache, transition queries, the captured game log and 15 public examples. Here `linked` means those 15 examples. Concordant observations are consolidated and counted in `copies`.
* **Payment.** `regular_payout_sats` is the operator's payout field, which may exceed the menu prediction. Excess equals sent less played. `refund_sats` is the reported return of excess at play. `claimed_total_sats` adds that refund to the reported payout, with zero excess contributing zero even if the refund field is absent. `unreturned_excess_sats` refers to the time of play. A later payment and any promotional prize have their own fields. The verified late payment amount resides in the separate chain file. The outpoint file keeps its announced transaction ID and leaves `reimbursement_sats` null.
* **Attribution.** Single-target outputs use the prior settlement linkage. `attributable_sats` takes the verified separate payout when available, otherwise the direct amount for a unique spend covering one bet by that actor. A shared direct payment cannot be divided reliably between bets. A batch comparison requires all constituent claims and excludes separately settled values from the ordinary sum. Multi-target deposits retain their keys, block, sent amount, applicable rules and available operator evidence. Their individual chain settlement fields remain unknown.
* **Rule evidence.** The height intervals are inclusive at the lower end and exclusive at the upper end. Their boundary heights implement the pre-existing reconstruction. The [observational brackets](bch-transitions.csv) express uncertainty about activation. Block 578,470 contains both menus and requires event overrides. Two unresolved events retain candidate regimes and thresholds. Exact height assignment elsewhere refers to the reconstruction. A menu snapshot supports the limits on its capture date.
* **Arithmetic.** A reported win requires a roll below the game's threshold on the 65,536-value domain. For `operator` comparisons, multiply the played amount by the two-decimal multiplier for a win and use zero for a loss. Compare the integer floor with the operator payout. For `gross_transfer` comparisons, use the ledger outcome, sent amount and attributable transfer in the absence of a cached game. The latter can include other payments. The residual is observed less predicted. Nearest with ties up, ceiling and double-precision truncation are compared separately. Null comparison flags indicate unavailable evidence.

## Local implementation

The C++17 driver [bch.cpp](bch.cpp) uses native DuckDB 1.5.5. [sources.sql](sources.sql) reads the [hashed inputs](input-checksums.sha256), [history.sql](history.sql) reconstructs the outpoints, [reports.sql](reports.sql) writes the tables and [checks.sql](checks.sql) raises errors on failed checks. All relative paths in the program and checksum files start in `generated/btc-multiplier-audit`.

The MSVC 14.44 x64 build uses the following command after loading `vcvars64.bat`. The current directory containing `duckdb.dll` must be on the process search path.

```bat
cl /nologo /O2 /fp:strict /EHsc /std:c++17 history\bch\bch.cpp /Fohistory\bch\bch.obj /Fehistory\bch\bch.exe duckdb.lib
```

The driver accepts `inspect` for SQL from standard input and `prepare` for SQL against the source views. The full build uses `run`. With verified complete shards, `resume` creates missing shards and merges them, `merge` reads all existing shards, and `reports` starts with the merged Parquet. These last four modes write reports and run the checks. The eleven address shards exclude the mixed block, which has its own file. Verify [shard hashes](shards.sha256) before reusing them.
