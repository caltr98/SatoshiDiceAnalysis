# BTC truncation and the additional May 2012 rule

This note describes the inputs and checks at this stage of reconstruction. See the [history overview](../README.md) for the order of the studies and the current tables.

The [15 December 2026 checks](arithmetic-floats.txt) covered 4,828,612 distinct outpoints, including 2,414,517 in the discovery partition and 2,414,095 in the test partition. The original and alternative files agreed on every shared column. Every partition label agreed with the last hexadecimal digit of the transaction hash. All nine additional payment flags and both signed residuals agreed with the independent calculations in both partitions. The three binary64 masks for the original ten schedules also agreed on all 144,858,360 bit comparisons.

The comparison keeps the original schedules. The additional rule uses a gross multiplier of 0.980 divided by the win probability, with 64,000 at threshold 1. The checker uses the exact fraction 49/50 and compares its product with the rounding interval around the observed gross payment. For binary64 it divides 64,225.28 by the threshold and multiplies by the stake. Loss payments use 1/200 of the stake, less 50,000 satoshis, with a minimum payment of one satoshi.

The hand checks below use a stake of 1,000,000 satoshis. Each column gives the net winning payment in satoshis. The simplified expression adds the constant to the coefficient divided by the win probability. The expanded expression subtracts the expected amount returned on losses from one minus the house edge before dividing by the win probability.

| Schedule | Threshold | Exact floor | Simplified, truncated | Expanded, truncated |
|---|---:|---:|---:|---:|
| BTC-4 | 32,000 | 1,962,040 | 1,962,039 | 1,962,039 |
| BTC-4 | 32,768 | 1,915,000 | 1,914,999 | 1,915,000 |
| BTC-6 | 32,768 | 1,907,000 | 1,906,999 | 1,907,000 |

These comparisons verify the stored results under each expression. Determining which expression the operator used requires historical payment evidence.

Run from the audit directory in an MSVC 14.44 x64 developer prompt. The checker uses DuckDB 1.5.5 with one thread and a 4 GiB limit.

```bat
set "PATH=%CD%;%PATH%"
cl.exe /nologo /std:c++17 /EHsc /O2 /fp:strict /W4 /utf-8 /permissive- history\qa\arithmetic-floats.cpp duckdb.lib /Fo:history\qa\arithmetic-floats.obj /Fe:history\qa\arithmetic-floats.exe
history\qa\arithmetic-floats.exe --test
history\qa\arithmetic-floats.exe
```
