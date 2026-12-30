# Reproducing the historical reconstruction

The programs use a working directory named `btc-multiplier-audit`. Each payment is keyed by chain, transaction hash and zero-based output number. Values are integer satoshis and times are UTC.

The saved data are in Parquet. C++17 programs call DuckDB 1.5.5 through its C API and execute the queries in the adjacent SQL files. Small CSVs make totals and exceptions easy to inspect. The programs use an in-memory database with disk spill. No persistent database server is required.

## Input layout

Read the CSV tables directly. To follow the original audit, place the contents of the btc-multiplier-audit folder in a working directory. Place announcements beside it in that directory. Place the folders bch, chain, limits, payouts, protocol, qa and register, along with driver.hpp, in its history subdirectory. The BTC settlement investigation is a sibling of the working directory. The capture scripts use a separate evidence/satoshidice directory and the config directory. In the original project, scripts and bch_integration were siblings at the source root. The latter is preserved in [bch/game-api](bch/game-api/bch_integration/). Archived source files preserve the original relative paths. References to the local chain parser now use a relative chain-inputs directory.

The extraction and replay programs require the original chain parser (read_ledger.h), DuckDB headers and libraries, source ledgers, validation inputs and local indexes. Those inputs are separate from the published summaries. For the later continuation analysis, the six SQL files in limits use a project root containing history, ledger and limits. They read dated prices and game records. The public CSVs include the resulting rates and prices. The later continuation estimates do not relabel an accepted bet.

## Reading the existing results

With the original ledger inputs, the following PowerShell commands use the compiled C++ reader. The first query groups the 169 earlier losses by the transaction that swept each deposit. The second reports coverage of the original BCH inventory. Neither changes a label.

```powershell
$env:PATH = (Get-Location).Path + ';' + $env:PATH
"SELECT spend_hash, count(*) AS deposits, sum(sent) AS sats FROM 'history/qa/btc-review.parquet' WHERE review='consolidation' AND old_win=0 GROUP BY spend_hash ORDER BY spend_hash" | & .\history\qa\view.exe
"SELECT disposition,count(*) AS deposits,sum(sent_sats) AS sats FROM 'history/bch/bch-outpoints.parquet' GROUP BY disposition ORDER BY disposition" | & .\history\qa\view.exe
```

Read the [BTC findings](qa/BTC.md) and [BCH findings](bch/linked-guide.md) before interpreting the individual rows. The [clock comparison](qa/btc-date-pairs.csv) concerns the day used for the roll. The [payout comparison](qa/btc-paired-clocks.csv) concerns the rule used to calculate the amount. The two comparisons have different denominators.

## Windows build

The local binaries were built with MSVC 14.44 x64, C++17, `/O2` and `/fp:strict`. The audit directory provides `duckdb.h`, `duckdb.lib` and `duckdb.dll`. Use an x64 developer prompt at the working directory. This example builds the consistency checker. The other entry points use the name of the corresponding .cpp file. Link `bcrypt.lib` for the local cryptographic checks.

```bat
set "PATH=%CD%;%PATH%"
cl.exe /nologo /std:c++17 /EHsc /O2 /fp:strict /utf-8 /I. history\qa\check-history.cpp /Fohistory\qa\check-history.obj /Fehistory\qa\check-history.exe duckdb.lib bcrypt.lib
```

The commands below describe a clean reconstruction with the existing input layout. Each program must exit successfully before its products are used. A file can be present even if a subsequent check failed. The saved results do not require a rebuild.

## Bitcoin

1. The original inputs (`input-checksums.sha256`), outcomes (`outcomes.parquet`) and [addresses](btc-multiplier-audit/multipliers.csv) define the earlier comparison. On the server, build [trace.cpp](chain/trace.cpp) as `trace.cpp` in the working directory specified below. It includes `../../read_ledger.h` and reads the service address catalogue, `finalBCUTXO` and `mapTxHash2Ids.csv`. Stream standard output through gzip to `chain.tsv.gz` with the pipeline exit status checked. Keep standard error in a separate log. The completed run (`chain.log`) records the source coverage, identifier range and target counts. Numeric identifiers are checked on each relevant transaction.
2. On the PC, keep the checked compressed trace under `history/chain`. Run `history\chain\reconcile.exe run`. The [loader](chain/load.sql) preserves exact inputs and marked recipients. The [link](chain/link.sql) and [inventory](chain/account.sql) account separately for deposits observed only in one source.
3. Run `history\payouts\payout.exe run` and `history\payouts\additional.exe run`. These are separate evaluations of the original schedules and the May 2012 alternative. The [integer audit](qa/arithmetic.md) and [binary64 audit](qa/arithmetic-floats.md) independently verify the calculations.
4. Follow the [roll procedure](protocol/README.md) and [limits procedure](limits/README.md). Run `history\limits\checks.exe`. Complete the [archive and recipient checks](qa/archive.md). The roll verifier checks the disclosed key against its prior commitment. The first UTC hour retains only determinate flags.
5. Run `history\register\align.exe run`, then `history\register\clocks.exe`. These produce `btc-evidence.parquet` and `btc-blocks.parquet`. Export the additional keys with `history\chain\additional-keys.exe` and the remaining earlier keys with [impact-keys.sql](chain/impact-keys.sql) via `history\qa\view.exe`. The server copy of `btc-evidence.parquet` is named `btc-evidence-complete.parquet`. Verify its digest before use.
6. On the server, run `extra-stage load` and `extra-verify compute` with the original 27 targets, original comparison, ten identified sweeps, additional keys, commitment records and disclosed historical game keys. Run `validate`, `effect`, `recipient-map scan` and `impact`. These modules retain all outputs, including unresolved payments. The merged table (`btc-outpoints.parquet`) contains 6,421,710 distinct outpoints.
7. Run `confirm` once the BCH deposit keys and early spend data are present. Its [BTC query](chain/confirm-btc.sql) reconstructs the earlier sample from the two input populations and checks the ten sweep totals. Run `confirm-clocks` for the [paired date diagnostic](chain/confirm-clocks.sql). Neither report feeds labels back into the reference.

## Bitcoin Cash

1. Run the [cached reconstruction](bch/README.md) and [BCH rule register](register/bch-guide.md). The former provides every deposit key. Only the subset with game evidence has a recorded amount played. Prior ledger outcomes remain separate from this evidence.
2. Use [multi-targets.sql](chain/multi-targets.sql) via the C++ reader and `history\chain\proof-export.exe keys` to obtain the transaction inventory and exact outpoints. On Satoshi run `multi-server scan` against the early export. It preserves all referenced outputs, including change, until the exact outpoint join. Use `confirm` to check deposits up to height 845676 against this early evidence.
3. Run `history\chain\multi-local.exe scan` for the 135 files at heights 845677 through 980113. A checkpoint is committed after the input matches, output lists and coverage have all been saved. A restart verifies the source size and modification time against the checkpoint. After 107 files, the local reader enabled the built-in file cache and prefetching for local Parquet files. The [reader](chain/multi-local-settings.sql) checks the three settings, keeps one thread and limits DuckDB to 256 MiB. The [coverage checks](chain/multi-local-check.sql) require continuous blocks and unique input keys. The checks include spends in this range of deposits made in the earlier range.
4. The separate transfers use `reimbursement` and `cash-cases scan` on the server, then `history\chain\check_payment.exe` and `history\chain\october.exe` on Windows. The [funding check](chain/public-funding.sql) traces the two October transactions and compares the cited addresses with the late input export. It is executed by `history\qa\view.exe` with the same `checked` macro as [driver.hpp](driver.hpp).
5. The linked BCH collection supplies the completed operator audit. Do not query the service from this pipeline. Use the audited transaction and output Parquet files and their matching summary in `../bch-multi-output-980113`. Follow the [linked procedure](bch/linked-guide.md) and run `history\chain\proof-export.exe games`. The export includes previously assigned outputs and possible overlaps with single-target transactions.
6. On Satoshi use `cash-proof chain` for the [inputs and physical outputs](chain/proof-chain.sql). After the operator audit, run `cash-proof games`. The [payment join](chain/proof-games.sql) requires an exact amount and a decoded recipient. The [overlap checks](chain/proof-overlap.sql) test whether the same payment could belong to another claim. They keep individual matches distinct from claims supported only by an aggregate.

## Satoshi build and verification

The server working directory contains the same relative `history` paths as Windows. The project already supplies the native DuckDB 1.5.5 library through its environment. The build links that library and its runtime dependencies. The analysis runs in C++. For the layout used here the following is an example of a server build and invocation.

```sh
umask 077
export OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=1
lib=../../env/python/cpython-3.11.18-linux-x86_64-gnu/lib
export LD_LIBRARY_PATH="$lib:$LD_LIBRARY_PATH"
g++ -std=c++17 -O3 -fopenmp -ffp-contract=off -I. history/chain/confirm-clocks.cpp \
  ../../py/lib/python3.11/site-packages/_duckdb.cpython-311-x86_64-linux-gnu.so \
  -L"$lib" -Wl,--no-as-needed -lpython3.11 -lcrypto -pthread -o confirm-clocks
flock ../heavy.lock /usr/bin/time -v ./confirm-clocks
```

The original run checked the archive and member digests on transfer.

## Final checks

Run `history\register\register-rules.exe` after the linked summary is complete, then `history\qa\check-history.exe btc` and `history\qa\check-history.exe bch`. The register checks the exported CSVs after reading them back. The two checkers compare independent summaries, counts of distinct keys, clock assignments, recorded stakes and payments. They stop on a failed equality. These are consistency checks. They cannot establish unobserved game decisions or identify the purpose of an ambiguous transfer.
