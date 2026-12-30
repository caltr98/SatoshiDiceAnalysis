# SatoshiDiceAnalysis

`SatoshiDiceAnalysis` builds a local SQLite database from the SatoshiDice datasets and runs strategy analyses such as Martingale, FlatBet, and d'Alembert.

For the current Bitcoin and Bitcoin Cash study, see the [SatoshiDice replication code](https://github.com/caltr98/SatoshiDice-Replication) and the [dataset on Hugging Face](https://huggingface.co/datasets/caltr98/SatoshiDice). The replication repository includes worked examples, aggregate results and both consecutive and overlapping recovery streaks. Its [source guide](https://github.com/caltr98/SatoshiDice-Replication/blob/main/docs/data_sources.md) distinguishes the current wager counts from the earlier extract used below.

Run all commands from the repository root unless noted otherwise.

## Journal evidence

The [revised journal analysis](evidence/journal-results/reference-order/) covers 6,356,403 BTC and 4,372,840 BCH bets. It includes the [analysis code](evidence/journal-results/reference-order/code/), [aggregate results](evidence/journal-results/reference-order/results/) and an alternative treatment of ten BCH deposits. We match individual bets across consecutive transactions of each player. The main analysis counts 1,611,885 streaks across three overlapping strategies. Martingale and D'Alembert require an increase in the stake immediately after at least one loss. We compare four matching rules under three transaction orders and retain earlier transaction and address analyses as benchmarks.

The [journal robustness checks](evidence/journal-results/reference-order/review-12/) include outcome permutations, validation of BCH settlements, two payment rematches, the timing of gains relative to the first raise, concentration and overlap. The [synthetic example](evidence/journal-results/reference-order/review-12/example/) runs without the private histories.

The [historical reconstruction](evidence/service-history/) links the [chronology](evidence/service-history/chronology.csv) to the [rule register](evidence/service-history/register/historical-rules.csv), archived menus, game records, payment checks and [daily betting limits in dollars](evidence/service-history/limits/daily-limits-usd.csv). The [current Table 3](evidence/service-history/table3.csv) excludes ten payments that the [earlier classification](evidence/payment-classification/) counted as wins. [Funding and payout destinations](evidence/wager-flows/) gives the sources for Figure 1, the proportional allocations and their feasible ranges.

The SQLite notebook workflow below describes the earlier analysis.

## Prerequisites

- Python `3.10+`
Files from Zenodo: https://zenodo.org/uploads/19512775
- `filteredDice.txt` from Zenodo
- `filteredDicemapTxHash2Ids.csv`
- optional `keys.csv`

Other file:
- a WalletExplorer CSV snapshot from WalletExplorer: https://www.walletexplorer.com/wallet/SatoshiDice.com-original?format=csv&page=all

All required input files are provided on Zenodo and WalletExplorer.

Install the Python packages used by the DB builder and plotting scripts:

```bash
pip install pandas plotly kaleido matplotlib seaborn tqdm requests
```

## Build From Scratch

This project uses SQLite, not MySQL.

Start from a clean workspace, or delete any existing `my_wallet_data.db*` files before rebuilding.

### 1. Remap `filteredDice` to real txids

If your `filteredDice.txt` still contains numeric ids, rewrite it first:

```bash
python3 scripts/remap_filtered_dice_txids.py \
  --input filteredDice.txt \
  --mapping filteredDicemapTxHash2Ids.csv \
  --output filteredDice.real_txids.txt
```

If you want to overwrite the source file in place, add `--in-place` and omit `--output`.

### 2. Create the empty database schema

```bash
python3 -c "from SatoshiDice.core.initialize_db import setup_database; setup_database()"
```

This creates `my_wallet_data.db` with the core tables.

### 3. Load WalletExplorer data and enrich it from `filteredDice`

Use the WalletExplorer CSV to populate wallet ids and then enrich the DB from `filteredDice`:

```bash
python3 scripts/augment_existing_db_from_filtered_dice.py \
  --db my_wallet_data.db \
  --filtered-dice filteredDice.real_txids.txt \
  --wallet-explorer-csv walletexplorer-0050fa30353702a9.csv \
  --secret-key-path keys.csv \
  --rebuild-player-tables \
  --rebuild-top-tables
```

If you do not want any WalletExplorer API calls during the build, add:
`--no-wallet-explorer-api-topup --no-api-fallback` to that command.

If you skipped `--secret-key-path` during the first build and want to fill the validation columns later, run:

```bash
python3 scripts/backfill_wager_validation.py \
  --db my_wallet_data.db \
  --filtered-dice filteredDice.real_txids.txt \
  --secret-key-path keys.csv
```

### What the DB Holds

The DB holds tables such as:

- `satoshi_tx_received`
- `satoshi_tx_sent`
- `satoshi_addresses`
- `inputs`
- `outputs`
- `dice_chances`
- `player_wallets` if `--rebuild-player-tables` is used
- `top_player_wallets` if `--rebuild-top-tables` is used
- `wager_events` unless `--skip-wager-events` is used

`wager_events` powers the default `wager_table` outcome mode used by the analysis scripts.

## Run The Analyses

All global results are written under:

```text
SatoshiDiceAnalysis/Analysis_Results/Global_Results
```

unless you override `--save-path`.

### Combined Progression Run

To run Martingale, consecutive-loss d'Alembert, and FlatBet together in one pass:

```bash
python3 SatoshiDiceAnalysis/scripts/run_progression_analyses.py \
  --db SatoshiDiceAnalysis/my_wallet_data.db
```

Useful options:

```bash
python3 SatoshiDiceAnalysis/scripts/run_progression_analyses.py \
  --db SatoshiDiceAnalysis/my_wallet_data.db \
  --limit 500 \
  --martingale-min-length 6 \
  --alembert-min-length 6 \
  --flatbet-min-length 6 \
  --include-detail-csv \
  --generate-wallet-winrates
```

### Run A Single Strategy

#### Martingale

```bash
python3 SatoshiDiceAnalysis/scripts/run_martingale_analysis.py \
  --db SatoshiDiceAnalysis/my_wallet_data.db
```

#### FlatBet

```bash
python3 SatoshiDiceAnalysis/scripts/run_flatbet_analysis.py \
  --db SatoshiDiceAnalysis/my_wallet_data.db
```

#### d'Alembert

The default d'Alembert script uses the stricter consecutive-loss variant:
streaks must start with a loss and contain at least two consecutive losses.

```bash
python3 SatoshiDiceAnalysis/scripts/run_alembert_analysis.py \
  --db SatoshiDiceAnalysis/my_wallet_data.db
```

#### Winrate Only

```bash
python3 SatoshiDiceAnalysis/scripts/run_winrate_analysis.py \
  --db SatoshiDiceAnalysis/my_wallet_data.db
```

### Outcome Modes

The single-strategy scripts support:

- `wager_table` (default): reads the materialized `wager_events` table
- `blockchain`: derives wins from on-chain payout behavior
- `hash`: recomputes wins from SatoshiDice secrets

Example using hash mode:

```bash
python3 SatoshiDiceAnalysis/scripts/run_martingale_analysis.py \
  --db SatoshiDiceAnalysis/my_wallet_data.db \
  --filtered-dice filteredDice.real_txids.txt \
  --secret-keys keys.csv \
  --outcome-mode hash
```

## 4. Where Results Are Stored

By default, analysis scripts write into:

```text
SatoshiDiceAnalysis/Analysis_Results/Global_Results
```

Inside that folder you will typically find one directory per strategy:

```text
SatoshiDiceAnalysis/Analysis_Results/Global_Results/Martingale
SatoshiDiceAnalysis/Analysis_Results/Global_Results/Alembert
SatoshiDiceAnalysis/Analysis_Results/Global_Results/FlatBet
SatoshiDiceAnalysis/Analysis_Results/Global_Results/WinrateFinder
```

Outputs inside each strategy folder include:

- summary text files
- plot payload JSON files
- wallet leaderboard CSVs
- optional detailed CSVs
- `.html` plots
- `.pdf` plots

### Default Filename Prefixes

- combined progression run: `progression_stats`
- single Martingale run: `martingale_stats`
- single FlatBet run: `flatbet_stats`
- single d'Alembert run: `alembert_consloss_stats`
- single Winrate run: `winrate_stats`

## 5. Rebuild Plots Without Recomputing The Analysis

If you already have a `*_plot_payload.json`, you can redraw the HTML/PDF plots without rerunning the DB analysis:

```bash
python3 SatoshiDiceAnalysis/scripts/rebuild_global_plots.py \
  --payload SatoshiDiceAnalysis/Analysis_Results/Global_Results/Martingale/progression_stats_Martingale_plot_payload.json \
  --payload SatoshiDiceAnalysis/Analysis_Results/Global_Results/FlatBet/progression_stats_FlatBet_plot_payload.json
```
