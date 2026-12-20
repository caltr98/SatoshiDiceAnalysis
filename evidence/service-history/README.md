# Evidence on the history of SatoshiDice

This folder holds the evidence behind the dated changes to SatoshiDice in Table 1 of *When Bitcoin Rolls the Dice: Gambling Patterns in SatoshiDice on Bitcoin and Bitcoin Cash, 2012–2026*. It covers house edges, deductions from payments, payments on losses, stake limits, confirmation policies, ownership and the Bitcoin Cash rule changes.

## Files

| File | Contents |
|---|---|
| `chronology.csv` | 199 dated entries from 2012 to 2026: operator posts, community reports, archived rules, operator game records and payment observations. Each entry gives the source URL, what the source reports, what it actually dates (`applicability`) and its limits. `capture_sha256` identifies the page we captured. |
| `register/btc-rules.csv` | Reconstructed BTC payment rules by address and block range: multiplier, loss fraction, deduction, minimum payment on a loss and stake limits, with the evidence status of each rule. |
| `register/btc-markers.csv`, `register/btc-runs.csv`, `register/btc-boundary-blocks.csv`, `register/btc-clock-coverage.csv` | The payment observations that date each BTC rule change, such as the first and last blocks with a 5,430 or 5,460 satoshi payment on a loss. |
| `register/bch-rules.csv` | Reconstructed BCH rules by address, with stake limits from the archived menus. |
| `bch/bch-menu.csv` | Thresholds, multipliers and stake limits in each archived capture of the BCH rules endpoint, with the SHA-256 of the capture. |
| `bch/bch-epochs.csv`, `bch/bch-transitions.csv` | The four BCH rule sets and the blocks and games that bracket each change. |
| `bch/bch-payouts.csv`, `bch/bch-exceptions.csv`, `bch/bch-overrides.csv` | Checks of BCH payments against each rule set, and bets whose operator record departs from the address menu. |
| `qa/`, `limits/`, `chain/` | Comparisons and coverage tables cited in the `source` column of the BTC rules. |
| `btc-2017-consolidation.csv` | The June 2017 transactions that spent older BTC betting outputs without settling individual bets. |

## Reading the files

Dates in the first column of `chronology.csv` refer to a post, a capture, a game or a transaction, and these clocks can disagree. Times are UTC for blocks and games. Forum times are those shown to a reader who is not logged in.

The `source` column of the rule tables gives paths relative to `register/`. The [payment reconstruction sources](../journal-results/reference-order/review-12/reconstruction/) include the payout and rule register code. The underlying block table `btc-blocks.parquet` and wager ledgers remain private. Entries that rest on the ledgers say so. The ledgers are not publicly available.

## Ownership and sources for the paper

The two Sale rows in Table 1 refer to different assets. The [July 2013 announcement](https://bitcointalk.org/index.php?topic=101902.msg2751536) and [SEC order](https://www.sec.gov/files/litigation/admin/2014/33-9592.pdf) document a business sale. In September 2017 the [operator announced new ownership](https://bitcointalk.org/index.php?topic=77870.msg21460654). A [community report](https://bitcointalk.org/index.php?topic=77870.msg22044875) describes a domain sale, while a [spokesperson suggested repossession](https://bitcointalk.org/index.php?topic=77870.msg21485128). September dates the reports. The exact transfer date and terms remain unknown.

The [archived FAQ](https://web.archive.org/web/20150814054105id_/https://satoshidice.com/faq/) explains why Classic required confirmation by August 2015. The [June 2016 notice](https://bitcointalk.org/index.php?topic=77870.msg15142135) confirms suspension. The [BCH announcement](https://bitcointalk.org/index.php?topic=77870.msg22094743) followed the first observed BCH bet.

For the estimate of up to 80% of transactions, see [Böhme, Christin, Edelman and Moore (2015), p. 224](https://doi.org/10.1257/jep.29.2.213). [Badev and Chen (2014), Figure 13](https://www.federalreserve.gov/econresdata/feds/2014/files/2014104pap.pdf) separately compare transaction volumes. The [source list](sources.bib) gives the paper's citations for service history. See [payment classification](../payment-classification/) for Table 2.
