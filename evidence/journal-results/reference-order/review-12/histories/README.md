# Checks on the reference histories

The reference matching, 5% tolerance, two-bet minimum, raise certification and payment requirements are unchanged. Each row for a strategy uses **retained individual histories** from that matching. These checks filter or partition the histories. They do not rematch the remaining bets. Rule 1 denotes Flat Betting, 2 Martingale and 3 D'Alembert. The same bet can enter more than one rule.

## Reading the results

### When did the gain occur?

The opening stake sets both the unit of profit and the unit of capital. An opening stake is the amount accepted by the house. The calculation permits immediate reuse of payments and considers one sequence in isolation. It omits excess deposits later refunded, network fees and funds committed elsewhere. We select histories using their entire path, including a later increase after a loss. The first hit can precede this increase.

* `*-passage.csv` partitions the original denominator at each of the 34 targets for both progressions. A blank capital field means enough capital to play the whole path. Other rows correspond to the four labelled bankroll ticks. A zero target means any strictly positive gain. For other targets the inequality includes equality. The columns count first hits **before** the first raise, **on or after** that raise, and histories that did not reach the target with that budget. A later hit does not enter a second time.
* `*-grid-checks.csv` records the number of distinct capital thresholds and both unrestricted counts per curve. The private check compared cumulative hits at all 350,010 thresholds against the reference curves. Reduced fractions that could reveal individual stakes stay with the private inputs.
* `*-phases.csv` prices every bet at that day's exchange rate. The second phase includes the first stake raised after a loss and every later stake. Returns divide aggregate net by turnover in the specified phase. This retrospective partition does not estimate what would happen if someone began playing at the first raise.

With one stake available and a target of one stake, all 15,445 BTC and 1,024 BCH Martingale successes came before the first raise. D'Alembert first reached the target on or after the first raise in 18 of 20,757 BTC and 7 of 1,844 BCH successes. From the first raise onward the BTC returns were −3.85% and −1.39% respectively. The BCH returns were −1.39% and −1.05%. The ordering reverses compared with the whole histories.

### What changes when the sample changes?

`*-subsets.csv` reports retained and excluded players and streaks, bet counts, finishes ahead, daily USD amounts, returns and hits of one initial stake. `reached` includes all bankrolls and `at1` limits capital to one stake. An empty subset has no defined return. Each row starts from the reference population.

* `strict_raise` requires at least one post-loss stake above 105% of the preceding stake. An exact integer comparison excludes equality. This condition tests a stricter raise within each selected history. A bet can still overlap another Flat sequence.
* `earlier` requires at least one post-loss increase in a block strictly later than the previous loss's settlement. `direct` requires the raising transaction to spend an output of the preceding loss's settlement transaction, including within a block. `supported` includes either condition. `payout_spent` additionally requires direct reuse of the exact positive payout outpoint. A BCH settlement often spends the bet without returning anything to the player. A dependency on the settlement transaction can therefore refer to another output. Neither confirmation order nor a spending dependency demonstrates knowledge of the outcome. A history qualifies if any raise satisfies the stated condition.
* `*-witnesses.csv` records the evidence for each raise. `covered` indicates that the number of joined inputs equals the transaction input count. Histories with several raises can contribute to multiple witness rows. Use the subset file for distinct history counts.
* `omit_largest` and `omit_top1pct` rank players separately within each chain and strategy by total USD turnover in those histories, breaking ties by cluster identifier. Omit the largest player or the largest 1%, rounding the count upward.
* `omit_custodial` excludes actors with a nonconflicting, nonbanned label tagged as an exchange or wallet service in the funding study. We apply the label to the bettor cluster itself. Transfers to or from a service do not suffice. These labels give incomplete coverage of custodial activity.
* `omit_mixed` excludes clusters associated with several historical WalletExplorer identifiers. `omit_either` combines these exclusions. `*-labels.csv` partitions the reference populations by label coverage. The WalletExplorer comparison concerns historical BTC inputs. It has very little coverage of BCH bettors. We leave unmapped players in the sample.
* Both `*-wallets.csv` files reproduce the **same historical** comparison after applying the existing crosswalk to the current clusters. The 2,743,083 observations are mapped wallet and address pairs. The historical comparison omits CoinJoinMess. The pair totals used for the agreement score count ordered pairs of different observations. The mapping splits 459 historical wallets and links 75 clusters to multiple historical wallets. Agreement measures consistency with another address partition, not ownership.
* `*-overlap.csv` compares each strategy pair. One identical history requires equal length and the same betting output at every position. The two counts of histories touching the other strategy include partial overlaps. Summing them would count shared bets repeatedly.

### Why did BCH Flat histories generate a large gain?

`BCH-continuation.csv` includes every eligible Flat bet that did not continue a preceding Flat sequence. Even a sequence with incomplete payments can have an incoming link. The denominator therefore includes unmatched single bets and excludes all continuations. A starter with an outgoing link belongs to a candidate. A retained starter requires complete payments over the whole candidate. A win is coded 1, a loss 0 and an unresolved outcome −1. The comparison conditions on realised histories and does not establish a causal response.

Among 779,477 winning starters, 175,448 opened retained sequences (22.51%). Among 2,765,066 losing starters, 182,603 did so (6.60%). The retained winners gained $11,469,443 on the opening bets and the losers lost $1,703,429. The difference accounts for $9,766,014 of the overall gain of $9,799,989.

`BCH-flat-audit.csv` reconciles all opening prizes against the original physical outputs and the later recovered payments. Of 175,448 winning openings, 175,423 have an output equal to the observed prize, 12 include a refund and 13 contain an additional transfer. The 69 lower-than-advertised prizes are included at their observed value. A zero prize on a loss describes the outcome classification in the ledger. This check validates the accounting conditional on that classification.

`BCH-flat-concentration.csv` reports opening gains ranked by individual gain. The largest 1% uses the ceiling of the number of winning and losing openings combined. The player exclusions in the subset file instead rank turnover across complete histories. Omitting the top 1% of players by Flat turnover leaves $5,731,827 of aggregate gain.

## Reproduction and checks

Run `duckdb :memory: < verify.sql` from this directory to check the public CSVs against one another and the original aggregate tables. The checks reconcile counts and monetary amounts before interpreting differences. Dollar checks in the public comparison use cents. The private checks on phase amounts retain the integer price scale.

For a private rebuild, place the SQL files, `run.sh` and `stage.py` in `validation/review-12/histories/` of the frozen Satoshi workspace and run `bash run.sh`. This uses DuckDB 1.5.5 with two threads, 4 GB of memory and the shared heavy-job lock. Run after the reference matching and journal stages in the main reproduction instructions. The inputs also include the original funding transaction exports in `sd-history-rebuild-980113-payment-combined/figure4`, the additional payment evidence in `sd-history-rebuild-980113-game-records` and the existing historical wallet overlap and cluster crosswalk files. No raw bet, wallet, address or transaction identifiers are exported. Keep the scratch directory private.
