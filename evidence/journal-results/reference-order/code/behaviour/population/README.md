# Players and returns

20 December 2026. Reproduce the previous table before replacing the BCH ledger, then compare both revised scenarios. All work uses Satoshi's existing environment. From behaviour/population/ in a fresh copy of the run with verified inputs, run the following in sequence.

```sh
bash all.sh BTC BCH-base BCH BCH-unresolved >population.log 2>&1
bash finish.sh >finish.log 2>&1
sha256sum --quiet -c outputs.sha256
```

The previous/src/population.sql script owns the statistical definitions. The wrapper projects unused columns out of the largest staging table. The output files retain unrounded values, calibration by address, and sensitivity to the probabilities available in the event ledger. The model uses the previous normal 95% intervals with identity-clustered standard errors and finite-group correction. Ratios of net to stake use the same observations in numerator and denominator. Concentration includes all known stakes and selects the largest ceiling of 1% of players with such stakes, as before. Win rates require observable outcomes and probabilities. USD values use bet-date closing prices. The grouped labels refer to the number of betting outputs in each transaction. Each wager is one output.

The expected.csv file records the previous reported values and aggregate controls. display.py verifies the displayed precision against that row for BTC and BCH-base, recomputes transaction metadata with previous/src/inputs.sql, and checks prior identity totals and the previous 24 cross-chain identities. Both revised variants also have 24 overlapping identities. Use table.csv for the population table, identities.csv for combined identities and the two calibration CSVs for Figure 3.

Figure 3 draws the three original panels with the original sort, point colors and ten-character address prefixes. The standalone document scales label size to 12 pt from the earlier 6.5 pt. The plotter checks vertical label separation before saving. Page placement determines the final printed size.

The revised analyses recover previously unclassified wins while excluding unsupported game classifications. If a wager is easier to recover after a win than a loss, this selection can raise the measured win rate among identified outcomes. The ten-case sensitivity addresses the classification of those ten payments only. It cannot establish that the overall recovered sample is representative.

The BTC and previous BCH checks passed. The two revised BCH variants agree on monetary results and on calibration and return percentages at the precision shown. Consult finish.log and the output manifest for verification.
