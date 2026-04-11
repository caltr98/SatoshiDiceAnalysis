# SatoshiDiceAnalysis

`SatoshiDiceAnalysis` builds a local SQLite database from the SatoshiDice datasets and runs strategy analyses such as Martingale, FlatBet, and d'Alembert. This README focuses on the practical workflow:

1. prepare the input data
2. initialize and build the database
3. run the analyses
4. find the generated results

Run all commands from the repository root unless noted otherwise.

## Prerequisites

- Python `3.10+`
- local input files:
  - `filteredDice.txt` or a remapped `filteredDice.real_txids.txt`
  - optional `filteredDicemapTxHash2Ids.csv`
  - optional WalletExplorer CSV
  - optional `keys.csv` for hash-based validation

Install the Python packages used by the DB builder and plotting scripts:

```bash
pip install pandas plotly kaleido matplotlib seaborn tqdm
```

## Input Files

The repo works primarily from `filteredDice`.

- `filteredDice.txt`: main transaction dataset
- `filteredDicemapTxHash2Ids.csv`: mapping from numeric tx ids to real tx hashes
- `walletexplorer-...csv`: optional CSV import for a larger wallet history
- `keys.csv`: optional secret keys used only for hash-based outcome validation

For a fresh analysis DB, `filteredDice` alone is not enough. The wallet-level analysis depends on WalletExplorer wallet ids, so a useful first-time build normally starts from the WalletExplorer CSV and then enriches those rows with `filteredDice`.

## 1. Inspect Or Remap `filteredDice`

To inspect the structure of `filteredDice.txt`:

```bash
python3 SatoshiDiceAnalysis/scripts/understand_filtered_dice.py \
  filteredDice.txt \
  --max-lines 1000 \
  --sample-size 10
```

If your `filteredDice.txt` still uses numeric tx ids, remap it to real hashes before DB enrichment:

```bash
python3 SatoshiDiceAnalysis/scripts/remap_filtered_dice_txids.py \
  --input filteredDice.txt \
  --mapping filteredDicemapTxHash2Ids.csv \
  --output filteredDice.real_txids.txt
```

Or replace the source file in place:

```bash
python3 SatoshiDiceAnalysis/scripts/remap_filtered_dice_txids.py --in-place
```

The remap script creates a sidecar index on first use:

```text
filteredDicemapTxHash2Ids.csv.index.sqlite
```

The DB enrichment step creates or reuses an index beside the dataset:

```text
filteredDice.txt.index.sqlite
```

## 2. Initialize And Build The Database

The main DB preparation entry point is:

```text
SatoshiDiceAnalysis/scripts/augment_existing_db_from_filtered_dice.py
```

Important: `augment_existing_db_from_filtered_dice.py` is an enrichment step. It expects the base SQLite schema to exist already, and a meaningful first-time build normally also needs the WalletExplorer CSV so the DB has wallet ids and bet/payout rows to enrich.

### Fresh Build From Scratch

Create the base schema once:

```bash
(cd SatoshiDiceAnalysis && python3 -c "from SatoshiDice.core.initialize_db import setup_database; setup_database()")
```

Then import the WalletExplorer CSV and enrich those rows from `filteredDice`:

```bash
python3 SatoshiDiceAnalysis/scripts/augment_existing_db_from_filtered_dice.py \
  --db SatoshiDiceAnalysis/my_wallet_data.db \
  --filtered-dice filteredDice.real_txids.txt \
  --wallet-explorer-csv walletexplorer-SatoshiDice_com-original-0050fa30353702a9.csv \
  --rebuild-player-tables \
  --rebuild-top-tables
```

If you do not have a remapped file yet, replace `filteredDice.real_txids.txt` with `filteredDice.txt`.

### Refresh Or Enrich An Existing DB

If `SatoshiDiceAnalysis/my_wallet_data.db` already exists and already contains the WalletExplorer rows, you can refresh the local transaction structure and derived tables with:

```bash
python3 SatoshiDiceAnalysis/scripts/augment_existing_db_from_filtered_dice.py \
  --db SatoshiDiceAnalysis/my_wallet_data.db \
  --filtered-dice filteredDice.real_txids.txt \
  --rebuild-player-tables \
  --rebuild-top-tables
```

### Optional Hash Validation Fields

If you also want same-day validation fields in `wager_events`, pass `keys.csv`:

```bash
python3 SatoshiDiceAnalysis/scripts/augment_existing_db_from_filtered_dice.py \
  --db SatoshiDiceAnalysis/my_wallet_data.db \
  --filtered-dice filteredDice.real_txids.txt \
  --secret-key-path keys.csv \
  --rebuild-player-tables \
  --rebuild-top-tables
```

### What The DB Build Produces

After schema initialization plus CSV/enrichment, the DB fills or refreshes tables such as:

- `satoshi_tx_received`
- `satoshi_tx_sent`
- `satoshi_addresses`
- `inputs`
- `outputs`
- `dice_chances`
- `player_wallets` if `--rebuild-player-tables` is used
- `top_player_wallets` if `--rebuild-top-tables` is used
- `wager_events` unless `--skip-wager-events` is used

`wager_events` is important because it powers the default `wager_table` outcome mode used by the analysis scripts.

## 3. Run The Analyses

All global results are written under:

```text
SatoshiDiceAnalysis/Analysis_Results/Global_Results
```

unless you override `--save-path`.

### Combined Progression Run

To run Martingale, d'Alembert, and FlatBet together in one pass:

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

`WinrateFinder` appears after you run `run_winrate_analysis.py`.

Typical outputs inside each strategy folder include:

- summary text files
- plot payload JSON files
- wallet leaderboard CSVs
- optional detailed CSVs
- `.html` plots
- `.pdf` plots

Examples:

```text
SatoshiDiceAnalysis/Analysis_Results/Global_Results/Martingale/progression_stats_Martingale_summary.txt
SatoshiDiceAnalysis/Analysis_Results/Global_Results/Martingale/progression_stats_Martingale_plot_payload.json
SatoshiDiceAnalysis/Analysis_Results/Global_Results/Martingale/Martingale_block_height_distances.html
SatoshiDiceAnalysis/Analysis_Results/Global_Results/FlatBet/FlatBet_net_btc_binned_summary.html
```

### Default Filename Prefixes

- combined progression run: `progression_stats`
- single Martingale run: `martingale_stats`
- single FlatBet run: `flatbet_stats`
- single d'Alembert run: `alembert_stats`
- single Winrate run: `winrate_stats`

This is why the summary and payload files differ slightly depending on which script generated them.

## 5. Rebuild Plots Without Recomputing The Analysis

If you already have a `*_plot_payload.json`, you can redraw the HTML/PDF plots without rerunning the DB analysis:

```bash
python3 SatoshiDiceAnalysis/scripts/rebuild_global_plots.py \
  --payload SatoshiDiceAnalysis/Analysis_Results/Global_Results/Martingale/progression_stats_Martingale_plot_payload.json \
  --payload SatoshiDiceAnalysis/Analysis_Results/Global_Results/FlatBet/progression_stats_FlatBet_plot_payload.json
```

This is the fastest option when you only changed plotting code or labels.

## 6. Practical End-To-End Example

### Step A: Build The DB

```bash
(cd SatoshiDiceAnalysis && python3 -c "from SatoshiDice.core.initialize_db import setup_database; setup_database()")

python3 SatoshiDiceAnalysis/scripts/augment_existing_db_from_filtered_dice.py \
  --db SatoshiDiceAnalysis/my_wallet_data.db \
  --filtered-dice filteredDice.real_txids.txt \
  --wallet-explorer-csv walletexplorer-SatoshiDice_com-original-0050fa30353702a9.csv \
  --rebuild-player-tables \
  --rebuild-top-tables
```

### Step B: Run All Progression Analyses

```bash
python3 SatoshiDiceAnalysis/scripts/run_progression_analyses.py \
  --db SatoshiDiceAnalysis/my_wallet_data.db
```

### Step C: Open The Results

Open, for example:

```text
SatoshiDiceAnalysis/Analysis_Results/Global_Results/Martingale
SatoshiDiceAnalysis/Analysis_Results/Global_Results/FlatBet
SatoshiDiceAnalysis/Analysis_Results/Global_Results/Alembert
```

## Notes

- For a first-time build, start with the WalletExplorer CSV. `filteredDice` is the local structural enrichment layer, not the wallet-ownership source.
- `filteredDice.txt` originally uses numeric transaction ids; remapping to real tx hashes is recommended when using `hash` mode.
- `block_pos` may remain `NULL` for rows that do not have that metadata available.
- If PDF plots fail to overwrite, close any open PDF viewer first.
