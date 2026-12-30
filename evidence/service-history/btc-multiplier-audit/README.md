# Bitcoin outcome audit

This note describes the inputs and checks at this stage of reconstruction. See the [history overview](../README.md) for the order of the studies and the current tables.

[Chronology and historical evidence](../announcements/README.md) · [Dated records](../announcements/announcements.csv) · [Checks](QA.md)

The January 2013 menu cannot describe every BTC wager from 2012 to 2016. The operator announced four changes to the house edge between May and July 2012. The same 0.01 BTC bet with a 50% chance of winning repeatedly returned 0.01885 BTC in June and 0.01907 BTC in July. A later change in the deduction raised the payment to 0.01957 BTC. A single multiplier and deduction would miss genuine winning payments.

This directory preserves the original diagnostic comparison. It does not replace the original ledger. The [shutdown investigation](../btc-settlement-end-20261215/README.md) identified 169 earlier losses that were actually linked to ten wallet consolidations. Excluding them leaves **4,797,879** of the original 4,798,048 bets, before any changes to the outcome rule. The 4 June 2016 transaction in block 414707 is the last ordinary settlement presently supported by evidence. The time the operator disabled betting remains unknown.

## What was measured

One row represents one transaction hash and zero-based output number from a single-target payment. Each row has equal weight. Historical coverage ends at height 306727. For this period we sum non-fee payments outside the service wallet, since the [developer allowed a different return address](https://bitcointalk.org/index.php?topic=77870.msg920153#msg920153). From 306728 the later source supplies the amount paid to the funding cluster. The direct amount paid to funding addresses remains available separately. A later cluster can include information from subsequent transactions. These are retrospective attributions.

| Population | Outpoints |
|---|---:|
| All observed single-target records | 4,830,565 |
| Outside the earlier candidate sources | 928 |
| In the original candidate sources | 4,829,637 |
| Previously accepted | 4,798,048 |
| Previously excluded | 31,589 |
| Individually attributable positive returns in the audit | 4,828,612 |
| Of these, previously accepted | 4,797,741 |
| Of these, previously excluded | 30,871 |

The individual-return comparison includes possible refunds. A positive payment alone does not establish that the casino played a bet. We excluded neither an outcome for lack of a published secret nor a late settlement by imposing an arbitrary wait. The closure evidence stops at block 762260. A lack of archived spend data is distinguished from a confirmed unspent output at the scan boundary.

### Payment rules

Let \(b\) be the stake, \(r\) the recorded return, \(f\) a candidate deduction in satoshis and \(t\) the game's threshold. For probability \(p=t/65536\), the trial model solves \(p m+(1-p)0.005=0.981\), giving \(m=0.005+0.976/p\). It describes a possible 1.9% gross edge with a 0.5% return on losses, before fees and minimum payments. The [18 January 2013 menu](https://web.archive.org/web/20130118133355id_/http://satoshidice.com/Bets.php) lists 1.844% for the exceptional \(t=1\) game. Both trial schedules use 64000× for that game. The other schedule uses the published multipliers throughout. The column name `precise` identifies this conditional model and does not imply historical accuracy.

For each schedule compare \(f\in\{0,10000,50000\}\) separately. Floor is the principal calculation. The grid also includes nearest integer with half ties rounded up, and ceiling. All arithmetic governing a match uses integers. The actual miner fee is a separate observation.

| Evidence bit | Condition for a positive individual return under floor rounding |
|---:|---|
| 1 | \(r+f\geq\lfloor mb\rfloor\), without an upper cap or tolerance |
| 2 | \(r=\max(d,\lfloor b/200\rfloor-f)\) for \(d=1\) or \(5460\) |
| 4 | \(r+f=b\) |

An amount may satisfy more than one condition. A payment below the win threshold does not automatically imply a loss. Each `menu_*` or `precise_*` integer mask preserves the matches for one floor comparison. The bitwise union across all six floor variants records **compatibility**. A single bit in the union gives a candidate. It does not identify a fee or establish that a rule applied. Multiple bits or none leave the outcome unresolved. The 5,430-satoshi minimum suggested by the data was outside the initial settings.

| Among 4,828,612 individual returns | Count |
|---|---:|
| Only a win compatible | 2,130,247 |
| Only a loss compatible | 2,518,416 |
| Only a refund compatible | 25,417 |
| More than one interpretation or no match | 154,532 |

The published schedule reproduces 422,566 returns exactly as a gross win less at least one candidate deduction. The conditional schedule reproduces 1,907,120, including all 422,566. The difference is 1,484,554. These are amount matches. They are not independent counts of correct outcomes.

### Checks against the roll

The audit uses the archived HMAC outcomes. During the first hour of the UTC day a block-day result enters the independent comparison only if the previous-day result exists and agrees. No reference roll was chosen by consulting a payment. Missing or conflicting secrets reduce coverage. The service could process a payment on a different day from the day of its block. Even an independently chosen reference is therefore fallible.

| Same 4,650,975 previously accepted payments with independent rolls | Classified win or loss | False wins against roll | False losses against roll | Withheld |
|---|---:|---:|---:|---:|
| Original ledger | 4,650,975 | 4,326 | 4,485 | 0 |
| More than half the stake | 4,650,975 | 4,376 | 4,491 | 0 |
| Exactly one compatible outcome across floor variants, excluding refund candidates | 4,503,185 | 4,094 | 4,467 | 147,790 |

The last row sets aside 42 refund candidates and 147,748 unresolved returns. On its 4,503,185 binary decisions the half-stake comparison gives exactly the same labels and the same 8,561 disagreements. Comparing just the two unadjusted error counts would be misleading. A separate set of 21,678 previously excluded returns also has independent rolls. Those rolls are evidence of a possible result, not evidence that an excluded payment was accepted by the service.

### Files

| File | Contents |
|---|---|
| outcomes.parquet | One row per outpoint. Previous labels, payments, roll-day checks, possible outcomes, flags, integer expectations, signed residuals and ratios. |
| exclusions.parquet | Union of old exclusions and records withheld from the binary comparison. Use `withheld_by_evidence` to distinguish them. |
| [multipliers.csv](multipliers.csv) | All 27 addresses, archived stake limits, published and conditional multipliers, exact matches and coverage. |
| [deductions.csv](deductions.csv) | Address by UTC wager month, original inclusion, period, schedule, rounding and deduction. Includes exact, above and below counts, minima, maximum and minimum residuals, and ties. |
| [classification-changes.csv](classification-changes.csv) | Counts and satoshi totals by prior result, eligibility, disposition and candidate evidence. |
| [roll-validation.csv](roll-validation.csv) | Confusion counts, abstentions, coverage and exact returns by address and source population. `ALL` rows already sum the addresses. |
| [announcements/announcements.csv](../announcements/announcements.csv) | Operator notices, community reports, game and payment observations, applicability and source links. |

A signed residual is rounded gross payout minus observed transfer. A ratio is \((r+f)/(mb)\) using the unrounded rational multiplier. Ratios are for inspection. Empty cells indicate missing or inapplicable evidence. In the validation file a zero classified count has an undefined disagreement rate. The report retains the original strict relative refund test for comparison, together with principal minus 10,000. The individual exact refund trials are distinct from this old test.

### Reproduction

The original build used MSVC 14.44.35207 x64, C++17 and the native Windows build of DuckDB 1.5.5. The [release archive](https://github.com/duckdb/duckdb/releases/download/v1.5.5/libduckdb-windows-amd64.zip) has SHA-256 `8375eb1fcf2212e8a0817950354815d4dde9dd383c2d9fa7b8975b71e278c1bd`. The connection uses four threads, 8 GiB for DuckDB, a 20 GiB temporary limit and UTC. Input paths are relative to this directory. The closure database is attached read-only.

In an x64 developer prompt the offline checks on the finished files are

```text
cl.exe /nologo /std:c++17 /EHsc /O2 /W4 /utf-8 /permissive- quality.cpp duckdb.lib /Fe:quality.exe
quality.exe
```

The commands below document the completed audit. Run them only for a separately authorized rebuild in an empty output location with the same relative source layout. The stages refuse to overwrite existing principal files.

```text
cl.exe /nologo /std:c++17 /EHsc /O2 /W4 /utf-8 /permissive- audit.cpp duckdb.lib /Fe:audit.exe
audit.exe stage
audit.exe classify
audit.exe reports
```

[inputs.hpp](inputs.hpp) defines the sources. [evidence.hpp](evidence.hpp) and [reconcile.hpp](reconcile.hpp) reconstruct and check the payments. [payouts.hpp](payouts.hpp) defines the arithmetic, [native.hpp](native.hpp) connects it to DuckDB, [classify.hpp](classify.hpp) records the six floor comparisons, and [summaries.hpp](summaries.hpp) aggregates the 18 combinations. [quality.cpp](quality.cpp) checks the saved results independently. The [chronology guide](../announcements/README.md) documents the public source collection. The ledger, strategy counts, manuscript and PDF were left untouched.
