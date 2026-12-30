# BCH rule reconstruction

This snapshot describes the earlier capture and calibration. For the full series, use the [combined register](../register/historical-rules.csv).

This directory replaces the former timeless BCH rule snapshot with four
address-specific threshold/multiplier regimes.  It was rebuilt from 12
complete first-party rule snapshots, recovered first-party games, targeted
first-party API records, and exact settlement payouts.

## Result

- Rule regimes: 4
- Addresses per regime: 11
- Accepted BCH events checked: 1,653,589
- Assigned exactly once: 1,653,587
- Unresolved: 2
- Multiply assigned: 0

## Address rule matrix

Each cell is `roll threshold @ payout multiplier`.  The exact null win
probability is `threshold / 65536` because the rule is `roll < threshold` on
the 16-bit roll domain.

| Address | Original | Intermediate | One-percent | Three-percent |
|---|---:|---:|---:|---:|
| `1DiceoejxZdTrYwu3FMP2Ldew91jq9L2u` | 64 @ 1013.74x | 65 @ 1000x | 65 @ 1000x | 64 @ 1000x |
| `1Dice115YcjDrPM9gXFW8iFV9S3j9MtERm` | 1024 @ 63.35x | 650 @ 100x | 649 @ 100x | 635 @ 100x |
| `1Dice1FZk6Ls5LKhnGMCLq47tg1DFG763e` | 4096 @ 15.83x | 1305 @ 50x | 1298 @ 50x | 1271 @ 50x |
| `1Dice1cF41TGRLoCTbtN33DSdPtTujzUzx` | 8192 @ 7.91x | 2609 @ 25x | 2596 @ 25x | 2542 @ 25x |
| `1Dice1wBBY22stCobuE1LJxHX5FNZ7U97N` | 16384 @ 3.95x | 6521 @ 10x | 6488 @ 10x | 6356 @ 10x |
| `1Dice5ycHmxDHUFVkdKGgrwsDDK1mPES3U` | 32678 @ 1.98x | 21736 @ 3x | 21627 @ 3x | 21189 @ 3x |
| `1Dice7JNVnvzyaenNyNcACuNnRVjt7jBrC` | 40960 @ 1.58x | 32604 @ 2x | 32440 @ 2x | 31784 @ 2x |
| `1Dice7v1M3me7dJGtTX6cqPggwGoRADVQJ` | 49152 @ 1.31x | 43472 @ 1.5x | 43253 @ 1.5x | 42379 @ 1.5x |
| `1Dice2wTatMqebSPsbG4gKgT3HfHznsHWi` | 24576 @ 2.63x | 49030 @ 1.33x | 48782 @ 1.33x | 47796 @ 1.33x |
| `1Dice81SKu2S1nAzRJUbvpr5LiNTzn7MDV` | 57344 @ 1.12x | 59280 @ 1.1x | 58982 @ 1.1x | 57789 @ 1.1x |
| `1Dice9GgmweQWxqdiu683E7bHfpb7MUXGd` | 61440 @ 1.05x | 62102 @ 1.05x | 61790 @ 1.05x | 60541 @ 1.05x |

## Calibration by address

This is the per-address comparison over the rule-aware candidate ledger. The
two unresolved transition events remain in the backing data and produce tiny
expected-rate ranges for their addresses.

| Address | Bets | Observed rate | Expected rate | Difference (pp) |
|---|---:|---:|---:|---:|
| `1Dice115YcjDrPM9gXFW8iFV9S3j9MtERm` | 86,707 | 0.010495 | 0.011230 | -0.0735 |
| `1Dice1FZk6Ls5LKhnGMCLq47tg1DFG763e` | 86,182 | 0.042271 | 0.042656 | -0.0385 |
| `1Dice1cF41TGRLoCTbtN33DSdPtTujzUzx` | 101,633 | 0.073126 | 0.073380 | -0.0255 |
| `1Dice1wBBY22stCobuE1LJxHX5FNZ7U97N` | 256,123 | 0.119212 | 0.119958 | -0.0746 |
| `1Dice2wTatMqebSPsbG4gKgT3HfHznsHWi` | 109,217 | 0.593653 | 0.596881 | -0.3228 |
| `1Dice5ycHmxDHUFVkdKGgrwsDDK1mPES3U` | 361,942 | 0.384611 | 0.386257–0.386257 | -0.1645–-0.1645 |
| `1Dice7JNVnvzyaenNyNcACuNnRVjt7jBrC` | 292,391 | 0.500665 | 0.501907 | -0.1242 |
| `1Dice7v1M3me7dJGtTX6cqPggwGoRADVQJ` | 150,337 | 0.675097 | 0.677542 | -0.2446 |
| `1Dice81SKu2S1nAzRJUbvpr5LiNTzn7MDV` | 69,297 | 0.887484 | 0.892299 | -0.4815 |
| `1Dice9GgmweQWxqdiu683E7bHfpb7MUXGd` | 82,196 | 0.932710 | 0.936891–0.936891 | -0.4181–-0.4181 |
| `1DiceoejxZdTrYwu3FMP2Ldew91jq9L2u` | 130,595 | 0.001080 | 0.000988 | 0.0092 |

### Per-address plots

- `plots/address_fairness_observed_vs_expected.pdf`: wager-weighted expected
  rate and observed rate for every address.
- `plots/address_fairness_winrate_difference.pdf`: observed minus expected
  win rate in percentage points for every address.

Both plots include all resolved events; no address or bet-count cutoff is
applied. Address event counts are printed directly on the axes.

The old ±5% refund-band exclusion is not used here. Ordinary 1.05× wins are
restored from the full candidate ledger. Batched settlements are allocated by
exact payout subset or first-party game outcome; unresolved batches and
partial returns remain in the separate exclusions table.

Archived policy text says below-minimum target payments are ignored, but the
exact early activation times of all minimum-stake changes are not proven.
Very small zero-return target payments can therefore bias this descriptive
calibration downward. Do not call it a definitive service-fairness test until
the policy epochs are independently reconstructed.

The regimes are `original`, `intermediate_low_edge`, `one_percent`, and
`three_percent`.  The 16 April 2019 transition occurs inside one BCH block;
chain order does not reproduce server receipt order, so exact first-party
event overrides are required.  This is why `event_rule_overrides.parquet`
exists alongside the compact height epochs.

The two unresolved events are listed in `unresolved_event_rules.parquet`
with both adjacent candidate thresholds and their probability interval.  No
default rule is silently assigned to them.

Stake-limit and refund-policy observations are kept separately.  Their
archive/publication dates are not represented as exact activation heights.

## Rebuild

```text
python scripts/reconstruct_bch_rule_history.py
python scripts/plot_bch_address_fairness.py
python scripts/reconstruct_bch_rule_history.py --refresh-api
```

The second command refreshes only the bounded transition scan.  It does not
crawl the chain or modify the immutable wager Parquet.
