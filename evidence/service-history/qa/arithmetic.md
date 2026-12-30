# Independent BTC arithmetic checks

This note describes the inputs and checks at this stage of reconstruction. See the [history overview](../README.md) for the order of the studies and the current tables.

On 15 December 2026 the [full check](arithmetic.txt) reconciled all 4,828,612 distinct eligible outpoints across 27 thresholds. All 386,288,960 bit comparisons agreed with the original ten schedules. The eight hand-calculated examples also passed.

The comparison covers one positive payment per eligible BTC outpoint. It takes the attribution in `outcomes.parquet` as given, including retrospective wallet links. It tests the implementation of the candidate formulas. Which schedule the operator used remains a separate question.

Run these commands from the audit directory in an MSVC 14.44 x64 developer prompt. DuckDB 1.5.5 runs with one thread, a 4 GiB memory limit and temporary storage under `history/qa/temp`.

```bat
set "PATH=%CD%;%PATH%"
cl.exe /nologo /std:c++17 /EHsc /O2 /fp:strict /W4 /utf-8 /permissive- history\qa\arithmetic.cpp duckdb.lib /Fo:history\qa\arithmetic.obj /Fe:history\qa\arithmetic.exe
history\qa\arithmetic.exe --test
history\qa\arithmetic.exe
```

The test uses eight hand-calculated rows. For example, at threshold 32,768 the BTC-7 multiplier is 1.957. A stake of 100,500 satoshis gives 196,678.5 satoshis before rounding. A payment of 196,679 matches nearest with ties up, ceiling and the lower bound. It misses the exact floor.

The full check requires 4,828,612 distinct outpoints across 27 thresholds in `history/payouts/matches.parquet`. It reconciles each hash, output index, threshold, stake and payment against eligible rows in `outcomes.parquet`. It rejects missing inputs, nonpositive amounts, nonpositive thresholds and null or out-of-range masks. A zero mask is valid.

The checker uses DuckDB integer quotients and remainders with `HUGEINT` numerators. It applies the 64,000 multiplier at threshold 1 and the ordinary formula at threshold 64,000. For each of the ten schedules it counts incorrect bits in the exact floor, nearest and ceiling win masks, the uncapped win lower bound, the three exact loss masks and the refund mask. It applies loss minima after deductions. A matching refund bit marks a possible return of principal. A payment can satisfy several conditions.
