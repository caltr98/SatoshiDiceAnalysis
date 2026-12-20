# Which findings depend on how a streak is defined?

We ran these checks using the [reference reconstruction](../) of 10,729,243 SatoshiDice bets. The reference analysis matches individual betting outputs across consecutive transactions within each player cluster. Multiple simultaneous bets can continue separate sequences. Both progressions require at least one actual increase after a loss. The matched histories overlap, and the same output can count once under each strategy.

## What changes at the first raise?

| Chain and progression | Streaks | Whole-streak return | Return from first raise | Target hits before raise with one stake | Target hits from raise with one stake |
|---|---:|---:|---:|---:|---:|
| BTC Martingale | 170,347 | −18.25% | −3.85% | 15,445 | 0 |
| BTC D'Alembert | 219,665 | −19.03% | −1.39% | 20,739 | 18 |
| BCH Martingale | 13,561 | −15.04% | −1.39% | 1,024 | 0 |
| BCH D'Alembert | 25,451 | −22.01% | −1.05% | 1,837 | 7 |

The denominators stay fixed. For the phase returns we divide the net result by turnover over the specified bets, using bet-day USD prices. The later phase begins with the bet whose stake rose after a loss. The target is a gain equal to one opening stake in the original currency. A first hit is counted once. The bankroll replay funds accepted stakes one streak at a time with immediate use of payments. Advancing excess deposits, paying transaction fees and financing simultaneous bets can require more money.

The [full history checks](histories/) cover all 34 profit targets and the plotted bankroll levels. The private audit reconciled all 350,010 distinct points at which the hit count can change. Overlap, concentration, identity and timing checks use the same reference histories.

### What falls before and from the qualifying increase?

Turnover and player net are in USD, rounded independently to the nearest dollar. “From” includes the first stake increase immediately following a loss. Gains in winning histories can be outweighed by larger losses elsewhere.

| Chain | Progression | Turnover before | Net before | Turnover from | Net from |
|---|---|---:|---:|---:|---:|
| BTC | Martingale | 5,597,216 | −2,891,952 | 12,990,740 | −500,329 |
| BTC | D'Alembert | 4,930,203 | −2,969,425 | 11,513,760 | −160,303 |
| BCH | Martingale | 325,376 | −223,446 | 1,278,694 | −17,732 |
| BCH | D'Alembert | 628,672 | −410,750 | 1,299,377 | −13,647 |

A loss on the opening bet is only one possible contribution to the first phase. For example, the BTC Martingale opening bets alone accounted for a net loss of $2,767,706. The second phase retains the original selection, even though its qualifying loss falls in the first phase.

### How sensitive is the comparison to settlement timing?

The following rows retain whole reference histories containing at least one post-loss raise with the stated timing evidence. The two conditions can occur together. “Direct” means spending any output of the previous loss's settlement transaction. “Later” means confirmation of the raise in a strictly later block than settlement. The two columns for returns use the entire selected streak.

| Chain | Condition | Martingale count | Return | D'Alembert count | Return |
|---|---|---:|---:|---:|---:|
| BTC | Later | 34,858 | −19.95% | 47,467 | −13.22% |
| BTC | Direct | 9,172 | −18.82% | 11,082 | −23.86% |
| BTC | Either | 40,825 | −19.40% | 55,076 | −13.92% |
| BCH | Later | 489 | −22.83% | 1,551 | −10.53% |
| BCH | Direct | 2 | +34.55% | 5 | −82.71% |
| BCH | Either | 490 | −22.84% | 1,556 | −11.32% |

On BTC the direct comparison favours Martingale and the later-block comparison favours D'Alembert. The BCH direct subset is too small to support a ranking. No qualifying BCH raise spent a positive payment from the preceding loss. The settlement could have other outputs. See [the definitions and sources](histories/).

## Why might other comparisons change?

* **Sequence overlap.** The same ordered bets qualify for both progressions in 105,654 BTC and 3,126 BCH histories. The groups are not independent.
* **Timing.** We separately retain whole streaks with at least one raise after a loss where the raising transaction spent a settlement output or appeared in a later block. In this subset D'Alembert had the smaller loss per dollar on both chains. Confirmation and spending order cannot establish when a player learnt the result.
* **Concentration.** Omitting the top 1% of players by turnover within each progression reverses the BCH return ranking. Restricting raises to increases above 5% or excluding labelled custodial and multi-wallet clusters preserves the original whole-streak ranking. Only three players in each BCH progression mapped to a historical WalletExplorer identity.
* **Flat Betting.** On BCH, 22.51% of winning bets without a matched predecessor started retained Flat streaks, compared with 6.60% of losses. The [opening payment audit](histories/results/BCH-flat-audit.csv) reconciles all 175,448 winning openings. The conditional gain cannot be interpreted as the expected return on a decision to repeat the stake.

## Can the payment records establish a loss?

The [masked BCH check](bch/) hid all 24,451 single-bet game records and their payment links. Seven loss predictions contradicted recorded wins and 5,517 games were unresolved. Without the treasury label learned from operator records, this test misses separate prizes. The [complete audit](bch/results/loss-evidence.csv) reconciles 1,084,670 unrecorded single-output inferred losses with their settlement evidence. It cannot rule out every unidentified or delayed payment.

We [rematched BCH twice](sensitivity/) under the reference order. Withholding 14,507 payment-only multi-output wins changed one selected history per progression. Withholding 154,303 inferred losses at the end of the observation period left both returns negative. The two tests use different exclusions.

## How many matches survive permutation?

We kept the stake paths and reference transaction order fixed. We shuffled outcomes within player, address, odds and rule period, keeping early shared draws together. Each permutation repeated the matching and raise checks. Both BTC counts exceeded all 99 permutation counts. Both BCH counts fell below all 99. The [permutation evidence](placebo/) includes every seed, medians and central 95% ranges.

| Chain | Progression | Observed | Median after shuffling | Minimum to maximum |
|---|---|---:|---:|---:|
| BTC | Martingale | 170,347 | 161,529 | 160,875 to 162,273 |
| BTC | D'Alembert | 219,665 | 193,906 | 193,208 to 194,608 |
| BCH | Martingale | 13,561 | 16,940 | 16,814 to 17,122 |
| BCH | D'Alembert | 25,451 | 29,017 | 28,829 to 29,198 |

Many stake patterns satisfy the rules even with shuffled outcomes. The contrast is conditional on the observed betting opportunities, stake paths and payment coverage. It does not measure intention or the financial performance of a simulated strategy.

## Reproduction

Run these commands from this directory. The public checks require Python with DuckDB (tested with 1.5.5). The example also needs Bash, GNU C++17, OpenMP and Boost headers.

```sh
python verify.py
bash example/check.sh
```

[verify.py](verify.py) checks file hashes, the original totals and each new set of aggregate tables. It rebuilds the permutation summary from the 99 seeds and the observed control in a temporary directory. The [synthetic example](example/) checks the original matcher on six fictitious outputs. See [the payment sources](reconstruction/) for upstream classification and [the incremental reconstruction guide](../code/REPRODUCE.md) for private dependencies. The release excludes linked player histories, transaction extracts and other private inputs. Full recomputation from the public package alone is therefore unavailable.
