# BTC Classic roll reconstruction

This note describes the inputs and checks at this stage of reconstruction. See the [history overview](../README.md) for the order of the studies and the current tables.

The roll check recovered **4,672,656 independent win or loss references** among 4,828,612 attributable returns. A roll below the game's threshold indicates a win if the house played the wager. A computed roll alone cannot establish that the house accepted the payment.

## Evidence and assumptions

The [operator's notice](https://bitcointalk.org/index.php?topic=77870.msg1431284#msg1431284) dates the message change to 3 January 2013 at 00:00 GMT. Before that instant the message was the displayed transaction hash. From that instant it included a colon followed by the zero-based output number in decimal. The [contemporary verification example](https://bitcointalk.org/index.php?topic=77870.msg1706266#msg1706266) uses the first four hexadecimal digits. We use HMAC-SHA512 with the daily plaintext as the ASCII key and read the first two digest bytes as an unsigned big-endian integer. Equality to the threshold loses.

The disclosure list (`keys.csv`) contains 793 distinct 64-character secrets. All 793 SHA-256 digests match the [archived commitments](https://web.archive.org/web/20141014051912id_/https://classic.satoshidice.com/files/daily-secret-hash.txt). The archive establishes consistency with those entries. It cannot establish when each commitment first became public. The entry for 4 June 2014 contains the sentinel `NULL`. From 20 June 2014 the archive contains a second commitment. The 2015 operator description says a positions key selects four hexadecimal digits. We have no paired plaintext disclosures for this period. The last archived commitment is dated 19 September 2014.

The block timestamp proxies the time the service first saw a payment. For 00:00 through 00:59 UTC we require the previous and current day's win flags to agree, using the protocol of each candidate date. This rule allows different numeric rolls to imply the same result. Outside that hour we use the block day. Processing delays can still cause discrepancies. No payout value, ledger label or payment-selected day enters this calculation.

## Files

* rolls.parquet contains one row per single-target outpoint in outcomes.parquet. Join by `bet_txid, bet_vout`. Restrict payment comparisons to `eligibility='eligible'` and non-null `independent_win`. The two alternative flags `hash_only_win` and `indexed_win` apply the same ambiguity rule with one construction held fixed on both days. Use rows where the two flags differ to distinguish the constructions.
* [coverage.csv](coverage.csv), [daily.csv](daily.csv) and [by-address.csv](by-address.csv) separate the even discovery transactions from the odd checks. Empty win or loss cells indicate no determinate flags. The daily distinguishing counts require both alternative flags.
* [commitments.csv](commitments.csv) lists checks by day without plaintext secrets. [uncached.csv](uncached.csv) lists every available block-day roll absent from the earlier audit. [QA.md](QA.md) reconciles these additions.
* [checksums.sha256](checksums.sha256) identifies sources, code and results relative to the audit directory.

## Reproduction

Use an x64 MSVC 14.44 developer prompt in `generated/btc-multiplier-audit` with the existing DuckDB 1.5.5 files. The executable uses eight DuckDB threads, 4 GiB memory, UTC and the audit's 20 GiB scratch limit. The `verify` command checks the saved Parquet and regenerates the summary CSV files. A separate authorized reconstruction in an empty output directory uses `build` in place of `verify`. The build refuses to replace an existing Parquet file.

```bat
set "PATH=%CD%;%PATH%"
cl.exe /nologo /std:c++17 /EHsc /O2 /fp:strict /W4 /utf-8 /permissive- history\protocol\rolls.cpp duckdb.lib bcrypt.lib /Fo:history\protocol\rolls.obj /Fe:history\protocol\rolls.exe
history\protocol\rolls.exe verify
```
