# BTC per-address fairness

This snapshot describes the earlier capture and calibration. For the full series, use the [combined register](../register/historical-rules.csv).

This directory contains the 27-address BTC observed-versus-expected
calibration. No address or bet-count cutoff is applied.

## Population and outcome sources

- Total identifiable events: 4,783,829.
- The ordinary 26 addresses use the immutable settlement-resolved BTC ledgers.
- The 1.004x address uses 25,903 rolls recomputed from the published daily
  HMAC secrets. This avoids treating its ordinary near-stake wins as refunds.
- Five legacy 1.004x events lack a usable daily secret.
- Another 1,123 post-key 1.004x candidates are excluded because the plaintext
  secrets are unavailable and payout size cannot distinguish a win from a
  refund reliably.

Expected probability is the exact address threshold divided by 65,536. The
table stores expected wins, Poisson-binomial variance, standardized residual,
and an exact two-sided p-value. Because BTC uses one fixed probability per
address, its Poisson-binomial distribution reduces exactly to a binomial
distribution; this is not a Poisson approximation.

The result is a probability-calibration diagnostic, not by itself proof that
every winning wager received the correct payout. Historical minimum/maximum
stake epochs also remain a limitation.

## Files

- `address_calibration.parquet`: one row per BTC betting address.
- `plots/address_fairness_observed_vs_expected.pdf` and `.png`.
- `plots/address_fairness_winrate_difference.pdf` and `.png`.

## Rebuild

```text
python scripts/materialize_btc_fairness_wagers.py
python scripts/build_btc_address_calibration.py
python scripts/plot_btc_address_fairness.py
```
