# Evidence on the history of SatoshiDice

This folder holds the evidence behind the dated changes to SatoshiDice in Table 1 of *When Bitcoin Rolls the Dice: Gambling Patterns in SatoshiDice on Bitcoin and Bitcoin Cash, 2012–2026*. It covers house edges, deductions from payments, payments on losses, stake limits, confirmation policies, ownership and the Bitcoin Cash rule changes.

## Files

| File | Contents |
|---|---|
| `chronology.csv` | 196 dated entries from 2012 to 2026: operator posts, community reports, archived rules, operator game records and payment observations. Each entry gives the source URL, what the source reports, what it actually dates (`applicability`) and its limits. `capture_sha256` identifies the page we captured. |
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

The `source` column of the rule tables gives paths relative to `register/`. A few sources are not included here: the payment-reconstruction code (`../payouts/*.hpp`, `*.cpp`), the block table `btc-blocks.parquet` and the wager ledgers. Entries that rest on the ledgers say so. The ledgers are not publicly available.
