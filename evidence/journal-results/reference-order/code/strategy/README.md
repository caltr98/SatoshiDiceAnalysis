# Reference order and parallel address progressions

Each player's transaction sequence uses block height and, among eligible transactions in a block, the smallest block position. The previous order directory supplies the transitive closure of spending paths including intermediate transactions. Rejected actions are skipped. Uncertain actions interrupt the relevant history. Projection to an address happens after ordering. Outputs within a transaction remain simultaneous.

Run from this directory on Satoshi after the corrected ledgers are available. The following commands assume a fresh output directory with source files, the existing previous and baseline links, and the same ledger and Python environment layout. Each stage acquires the shared lock. Builds use the journal-either scanner and independent audit directly. DuckDB runs two threads with a 4 GB limit. OpenMP uses eight workers for independent histories.

```bash
bash build.sh
bash run.sh BTC order nodes scan members profit compare payments check
bash run.sh BCH order nodes scan members profit variant_members payments check
bash figures/build.sh
```

The optional launch helper complete.sh records the exact sequence used to finish this run after the BTC replay audit. It waits for the two BCH ledger exit markers. It is not needed for a clean reproduction. The compare step only applies to BTC because its prior invariant solver used the same ledger. A separate BCH solver handles the corrected ledger.

The primary analysis groups Flat Betting by address and Martingale and D'Alembert by player. The parallel analysis also projects Martingale and D'Alembert by address. It only counts a streak if at least one step included executed bets at two or more addresses. It excludes exact duplicates of the same strategy in the primary population, using matched transactions with identical output counts. Each address is a subset of its transaction, so equality of counts at every step proves equality of outpoints. The two populations are separate and may share some bets. The audit also shows transactions with uncertain simultaneous participation.

The sequence file joins the ledger by actor, h and pos for barrier events. Sort by h and seq. The member key is chain, rule and whole_key within each analysis. Rule 1 denotes Flat Betting, 2 Martingale and 3 D'Alembert. The first step token identifies whole_key. The token is the lowest event ID in a step. Each member has a 1-based position within its streak and the reference rank arank within its player's history. The sequence number seq is projected by address where appropriate. The outpoints file maps the retained members to ledger IDs. A positive gaps count removes the whole streak from the common strategy population.

Use kept.parquet and the summary CSVs prefixed by chain for financial results. Stakes and gains are integer satoshis. The capital required to place step i equals its total stake less all gains up to i minus one. The maximum over the prefix is the starting bankroll needed for that prefix. Net gain strictly above zero defines the first profit. Positive targets use the prior 12-decimal grid applied to the entire opening stake. The hits file reports the first qualifying step and the required starting capital through that step. The curves file repeats the same reference count in both endpoints for compatibility with the earlier plotter. Its counts do not represent bounds. The raised flag in kept is a reference-order diagnostic. Only the separate all-order raise check can classify the manuscript's Yes, No and Unresolved groups.

The raw node and member USD products are preliminary floating point fields from Parquet. For exact attribution the profit stage computes fresh 38-digit decimal products of the step amounts by the transaction-day price. Divide priced_net and priced_stake by 10^20 for USD. The payments stage verifies these amounts by summing the outpoints independently. It also checks the step count, amount staked, net gain, first positive step, raise and capital. The check stage independently verifies the progression inequalities and constant multiplier. Diagnostic logs preserve earlier failed checks. See the final QA and bands CSVs for the corrected results.

## Variant check and audit history

The strict variants.sql diagnostic checked whether the alternative ledger would also preserve the simultaneous-address flag at every eligible step. It failed on three BCH address steps. Keep that test and its log. The separate variant_members.sql analysis traces those flags through the complete address-projected streaks. On the ten disputed wins, both ledgers interrupt the affected player and address streams. All primary detector inputs coincide, including the 509 Flat Betting streaks excluded for missing payments. In the secondary projection one Martingale and one D'Alembert membership disappear when the ten wins become unresolved. Each has two bets, approximately USD 0.43 in turnover and USD 0.02 in net gain. Do not mix this sensitivity case into the main results.

The first BTC outpoint check used the minimum outcome across simultaneous bets in its independent replay. This disagreed with the detector on four Flat Betting raise diagnostics, with every financial metric and strategy membership unchanged. The replay now verifies a common outcome across all simultaneous bets before coding a loss. The strict comparison is unchanged.

Figures 5 and 6 use the baseline journal-either plotters with reference-order inputs. Figure 5 reads per-value counts without player IDs. Figure 6 uses the first qualifying step's required capital for each target. For each of the 204 chain, strategy and target combinations we compare the plot’s endpoint and the four labelled budgets against direct hit counts. Keep individual histories and sensitive artefacts on Satoshi.
