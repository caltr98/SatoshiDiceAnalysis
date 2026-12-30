# Stake limits and game availability

## Limits used for the continuation analysis

The [daily schedule](daily-limits-usd.csv) covers the dates of observed wagers and settlements on both chains. A new row starts when the menu changes within a UTC day. The [source menus](captured-menus-usd.csv) include captures and dated transcriptions. The exchange rate is the daily closing price in dollars per coin. Two displays reported a negative maximum and were excluded from the available menus.

The [coverage table](coverage-usd.csv) lists 38,992 game and period observations on 1,433 BTC dates and 36,135 on 3,266 BCH dates. The [minimum](minimum-evidence-usd.csv) and [maximum](maximum-evidence-usd.csv) comparisons rank candidates from smallest to largest for each game and period. The dollar range reflects variation in the daily exchange rate.

Before BCH block 578,372 the second-lowest candidate minimum would have ruled out 222 operator records and 45,318 direct payments. The lowest candidate ruled out none. From block 578,372 through 627,750 both smaller candidates would have admitted all ten [explicit rejections](rejections.csv). The [counts](minimum-counts.csv) describe the comparison. Between documented menus the analysis used the most permissive limits consistent with the observations. Those boundaries are inferred.

The [operator post](https://bitcointalk.org/index.php?topic=77870.msg29171582#msg29171582) mentions games 138258 and 2355. A [historical screenshot](https://pdf.dfcfw.com/pdf/H3_AP201809101192082642_1.pdf#page=18) shows the limits on the 1.98 multiplier game. The [record for 9 November 2018](observations-usd.csv) at block 555955 illustrates the difference between the amount sent and the stake. Of $6,027.99 sent, $5,393.85 was wagered and $634.14 was excess. The ordinary payment was $10,679.82.

The [audit](final-audit.csv) covers 4,504,944 BCH outputs. The selected limits were consistent with 2,638,840 recorded stakes, 1,624 recorded caps and ten explicit rejections. An [implied ceiling](return-conflict.csv) conflicted with a larger paid wager on the same game in the same block. It did not override the larger payment. The original ledger retained 2,408 below-limit and 256 above-limit records. The [coverage table by strategy](ledger-coverage.csv) shows which streaks contain such records. The reconstruction supplies the terms of a hypothetical next wager.

The saved queries cover [evidence](evidence.sql), [rules](rules.sql), [calendar changes](calendar.sql), [menu conversions](captures-usd.sql), [candidate comparisons](comparison-usd.sql) and [daily conversions](dollars.sql).

## Native amounts and later revisions

The final schedules are [BTC-menu.txt](BTC-menu.txt) and [BCH-applied.txt](BCH-applied.txt). Each line gives the first and last block, game number, multiplier numerator and denominator, minimum stake, maximum stake and the rate flag. The two stake amounts are in the smallest native units. The [daily dollar table](daily-limits-usd.csv) uses the rate on each observed UTC date, including settlement dates. Its 75,127 rows retain changes within a day. The [BTC](BTC-daily-usd.csv) and [BCH](BCH-daily-usd.csv) files give the wager-day rates and aggregates.

The [candidate minima](minimum-comparison.csv), [candidate maxima](maximum-comparison.csv), [early caps](early-caps.csv), [ceiling evidence](ceiling-evidence.csv) and [period summaries](periods.csv) give the native values used in the comparisons. The [dated observations with transaction keys](dated-usd.csv) link to the public observations by game and day.

The earlier BCH-menu.txt, events-usd.csv, retained-ledger.csv and reconciliation.csv describe the intermediate reconstruction. After the calendar correction, the corresponding files are BCH-applied.txt, dated-usd.csv, ledger-coverage.csv and final-audit.csv. For example, the final ledger coverage identifies 21 affected open Martingale streaks, comprising 18 below and three above the reconstructed limits. The earlier coverage listed 20.

## Earlier BTC evidence

This note describes the inputs and checks at this stage of reconstruction. See the [history overview](../README.md) for the order of the studies and the current tables.

This section covers the 15 December 2026 review of the single-target BTC archive. Each transaction hash and output number contributes one observation. The payment archive (`outcomes.parquet`) supplies transfer amounts, recipient attribution and disposition. This review reads no prior win, loss or refund label. Multiple-target payments and independent recipient reconstruction belong to the separate chain review.

## Dated sources

* The [operator rules on 16 January 2013](https://web.archive.org/web/20130116012702/https://satoshidice.com/) describe a changing pool and a check before the roll. A stake could become invalid while the house processed earlier bets. See the archived text.
* The [18 January 2013 menu](https://web.archive.org/web/20130118133355id_/http://satoshidice.com/Bets.php) supplies all 27 addresses, thresholds and displayed limits. The program parses the raw page using the [existing parser](../btc-multiplier-audit/evidence.hpp) and checks it against both catalogues.
* [Forum observations](forum_evidence.csv) transcribe limits and summarise selected statements in the [cached thread](../announcements/cache/index.tsv). [Notices](notices.csv) preserve post links, posting time, author and edit information. They distinguish operator statements from player reports. The forum clock is the logged-out display. The menu clock is the archive capture time. Posting dates and block dates need not identify the hours when an operator enabled a rule.
* [Snapshots](snapshots.csv) contain integer satoshis. Each row refers to a particular observation. A blank minimum means the source did not give one. Keep negative displayed maxima as anomalies. Neither their sign nor a missing listing proves how an individual payment settled. The [player list](player_list.csv) checks which addresses a player named on 30 January 2014.

## Reading the comparisons

The stake bands are below 100,000, from 100,000 to 999,999, and at least 1,000,000 satoshis inclusive. A payment with an even last hexadecimal digit in its transaction hash belongs to discovery. Odd digits form the separate check. All comparisons retain this split. There is no sampling, weighting or resampling.

[Address totals](by_address.csv) and [daily counts](by_day.csv) distinguish full principal, principal less 10,000 or 50,000, amounts above principal and other positive amounts below it. The three principal comparisons are possible refunds. A genuine payout can equal a refund candidate. An amount above the principal can include another transfer. Amounts below the principal can include a win after fees. These descriptive comparisons do not establish that the casino played a wager.

[Coverage](coverage.csv) records the historical and extension populations separately. A total across several recipients or target inputs can be ambiguous. A shared spend alone cannot prove a batch refund. The original source reports some spending blocks only for the extension. The exceptions file (`exceptions.parquet`) keeps every output below 1,000,000 satoshis, any outside a reported range or facing an anomalous display on its block date, any with a possible principal or fee-reduced return, and every unattributed output. The original payout amount on an unattributed row can include a shared sum. Keep that amount separate from individual returns.

[Snapshot checks](snapshot_checks.csv) compare same-day payments to each dated display. One payment can appear against two conflicting reports. A display with no corresponding deposits contributes no comparison. Never sum across sources to estimate a population. [Transitions](transitions.csv) place each dated payment before, on or after relevant public notices about availability, minima, batch handling or closure. Reports overlap, so use one post at a time. Bounds are the earliest and latest observed blocks in each group. They do not imply uninterrupted acceptance. [Cited payments](cited_payments.csv) look up the hashes linked in posts 526, 1190 and 4119 on either side of the transfer.

## Reproduction and checks

Run from the BTC audit root in an x64 MSVC 14.44 prompt with its native DuckDB 1.5.5 library. Include the root on the DLL search path. The process applies eight DuckDB threads, a 4 GiB memory limit and local scratch in `history/limits/temp`. The shared connection sets UTC and a 20 GiB scratch ceiling. The census writes the private outputs for an approved fresh run.

```text
cl.exe /nologo /std:c++17 /EHsc /O2 /fp:strict /W4 /utf-8 /permissive- history\limits\limits.cpp duckdb.lib /Fo:history\limits\limits.obj /Fe:history\limits\limits.exe
history\limits\limits.exe census
```

[Source checks](sources.hpp) verify the full menu, the player list and the numeric fragments of the ten community reports. [Payment checks](returns.hpp) test outpoint uniqueness, target consistency, valid transaction hashes, eligibility and sweep totals. [Export checks](exports.hpp) reconcile the address, date, coverage and exception tables and independently reproduce the prior menu-date totals.
