# BTC archive coverage and recipient evidence

This note describes the inputs and checks at this stage of reconstruction. See the [history overview](../README.md) for the order of the studies and the current tables.

15 December 2026. Each BTC transaction hash and zero-based output index counts once. The [counts](archive-qa.tsv) retain the even and odd hash partitions. The 34 historical assignments and 18 extension totals below already belong to the 4,828,612 comparison returns.

## Where the archive loses 93,761 deposits

All 93,761 single-target deposits occur in the historical period, at blocks 177318 through 306688. Each has a distinct transaction hash and numeric transaction ID. For every one, the saved comparison (`archive-filtered.parquet`) found the corresponding ID in `filteredDice.txt` and matched the height, timestamp, betting address and integer satoshi value at that output index. The file uses numeric IDs, so this is a check against the chain ID mapping. It does not independently verify transaction hashes.

None of these deposit hashes occurs in the archived receipts, sent records or betting output extract. The [historical candidate query](../btc-multiplier-audit/evidence.hpp) starts from that output extract. The gap therefore precedes outcome classification. The local enrichment code looks up transaction hashes from the union of receipts and sent records. In this path, deposits absent from both cannot enter the archive simply because their outputs appear in the filtered file.

| Chain evidence for the deposit | Deposits | Distinct spending transactions | Archived sent records for the spend |
|---|---:|---:|---|
| Unique positive output to the first input | 93,712 | 93,712 | One fee row each |
| Unique positive output to the custom recipient | 15 | 15 | One fee row each |
| No direct match | 1 | 1 | One fee row |
| Two 32-satoshi outputs in block 215107 swept at 470777 | 2 | 1 | None |
| Unspent through block 762260 | 31 | 0 | None |

The 93,728 fee-only records describe the contents of the sent table. The spending transactions themselves include 93,727 direct matches under the [recipient rule](../chain/definitions.sql). Those matches alone cannot establish that the casino accepted the deposits for play.

Both importer versions can suppress counterparties. The older loader drops rows containing `CoinJoinMess` in either counterparty field. The filtered loader clears the affected field and requires a counterparty and amount to insert that side. A separate fee row can survive. This mechanism is consistent with the missing deposits and fee-only spends. The extracts do not contain the original labels for the missing rows. Without the source export and a record of the import used, we cannot distinguish that hypothesis from omissions in the export or other filtering, assign a cause to individual deposits or infer that they were CoinJoin transactions.

The reverse discrepancy is one archived 10,000-satoshi output, `049f0d58f15f3251024e2690b650eb0a9a323b69ed25a1bf7e94b4fadcd4675d:0`. It has no archived receipt, height, time or spending hash in the extract and no matching chain target. Its status remains unknown.

## The 139 outputs with no previously identified return

The comparison data record zero payout and zero recipient outputs for all 139. All have a direct match in the saved chain classification. A custom marker is a 543,210-satoshi output to a non-game address in the deposit transaction. The [chain trace](../chain/trace.cpp) counts outputs to that address in the spending transaction.

| Previous source | One marker and one payment to its address | No marker and one payment to the first input | Previous evidence |
|---|---:|---:|---|
| Historical | 115 | 2 | Receipt present, only fee rows for the spend |
| Extension | 22 | 0 | Recorded as `resolved_loss` with zero payout outputs |

For all 137 marker cases, the recipient ID differs from the first input ID and the amount at the marker address equals the positive direct amount. The two first-input cases are present in the key extract (`archive-keys.parquet`) and the additional keys (`additional-keys.parquet`). They fall outside the [recipient review extract's selection](../chain/account.sql), so this check confirms the first-input match count but does not independently reproduce those two amounts.

## The 34 historical assignments without a unique requested recipient

All 34 have a matching deposit, the same spending hash in both sources and one non-fee sent record. The original amount comes from that record. Each spend has two outputs and the numeric first input matches neither. The original wallet label for the sender equals the non-fee recipient label in 29 cases. The [address file](archive-addresses.csv) records equality and ordered address strings without the wallet labels.

| Numeric evidence | Outputs | Equal wallet labels | Additional evidence |
|---|---:|---:|---|
| Multiple distinct markers | 3 | 3 | One paid marker in each spend, with the archived amount |
| Other funding input | 1 | 1 | The matching output equals the archived amount |
| No direct match | 30 | 25 | The first archived input address equals the first spend output address in 25 |

The other-input case also has that textual first-address match. For these 26 records, the archived address strings and the numeric first-input test disagree. Of the five unequal wallet labels, one deposit (`321e1e78e1dbab8e845103b1b51fad43a2c385103c437eafd07e361f21f15ab0:43`) has no funding input recorded. The export preserves `first_id=-1` and the literal `NULL` for its input list. The [address lookups](archive-addresses.sql) order inputs and outputs by their stored indices. In the CSV, `marker_ids` counts distinct marker IDs. A wallet label match or a matching amount alone cannot identify the requested address. This local check leaves the assignments unchanged pending reconciliation with the numeric address map.

For the separate 18 extension totals, the archive counts two recipient outputs. Each spending transaction has two outputs and one first-input match. In all 18 cases the archived total exceeds that direct amount. The total and direct amount remain separate.

## Reproducibility

The [source definitions](archive-sources.sql), [key extraction](archive-keys.sql) and [numeric comparison](archive-filtered.sql) document the earlier materialization. The [wallet equality](archive-labels.sql) and [ordered address](archive-addresses.sql) queries generated targeted lookups for the [read-only SQLite helper](archive-db.cpp). This completion check used the resulting TSV and Parquet extracts. It did not repeat the raw scans or contact the server.

From the audit root, use the existing [C++17 driver](archive.cpp) with DuckDB 1.5.5. The first command below builds the driver from an MSVC 14.44 x64 developer prompt if needed. The export uses the saved TSV files. The [verification](archive-qa.sql) can run separately against the existing CSV. Each step uses one DuckDB thread and a 256 MiB query memory limit.

```powershell
cl.exe /nologo /std:c++17 /EHsc /O2 /fp:strict /I. history/qa/archive.cpp duckdb.lib /Fohistory/qa/archive.obj /Fehistory/qa/archive.exe
$env:PATH = (Get-Location).Path + ';' + $env:PATH
("SET memory_limit='256MiB';" + (Get-Content history/qa/archive-joins.sql -Raw)) | & .\history\qa\archive.exe
if ($LASTEXITCODE -ne 0) { throw 'Address export failed' }
$out = Get-Content history/qa/archive-qa.sql -Raw | & .\history\qa\archive.exe
if ($LASTEXITCODE -ne 0) { throw 'Archive checks failed' }
$out | Set-Content history/qa/archive-qa.tsv -Encoding ASCII
```

All eight SQL checks passed on the saved extracts. The 93,953 distinct review keys comprise 93,761 chain-only, one archive-only, 139 previously unattributed, 34 historical assignments and 18 extension totals. All 93,952 keys with a chain record have a unique filtered-file ID and agree on the checked fields. The 34-row CSV has SHA-256 `f9166af53ec86db0a3b245029def2c7cdad7090785d94582ce0ca4e925631942`.
