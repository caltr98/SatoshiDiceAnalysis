# SatoshiDice notices and rule changes

The [final chronology](../chronology.csv) extends this collection. The [source inventory](../raw/manifest.csv) identifies the saved pages.

The [chronology](announcements.csv) contains **196 entries**. Of these, 132 concern Bitcoin and 64 concern Bitcoin Cash. For each event, use the column `applicability` to decide what the source actually dates. The first column dates a post, a capture, a game or an observed transaction. These clocks can disagree. Times are UTC for block and game records. Forum times are those shown to a logged-out reader. A day without a time has day-level precision.

This collection preceded the 199-entry chronology in the parent directory. The later transaction checks are linked below.

## Bitcoin Cash

### The stake, the excess and the game result

A [player](https://www.reddit.com/r/btc/comments/gv16h7/) reported two bets on 2 June 2020. Both went to the same cluster in the current ledger. They were sent to different games. The service capped both wagers at **7.5 BCH**.

| Service date in UTC | Game | Odds | Sent | Played | Regular payout | Excess returned with the game | Total paid then |
|---|---|---:|---:|---:|---:|---:|---:|
| 14 May 2020 | [946144](cache/game-946144.json), loss | 1.33× | 34.48799768 | 7.5 | 0 | 0 | 0 |
| 29 May 2020 | [982652](cache/game-982652.json), win | 1.5× | 20 | 7.5 | 11.25 | 12.5 | 23.75 |

All amounts are BCH. For the loss, roll 53,389 exceeded the threshold 48,782. For the win, roll 38,763 was below 43,253. The latter transfer was \(7.5\times1.5+(20-7.5)=23.75\) BCH. Its net gain was 3.75 BCH. Multiplying the entire 20 BCH transfer by 1.5 would incorrectly predict a payment of 30 BCH.

The [rules captured in September 2017](https://web.archive.org/web/20170928003150id_/https://satoshidice.com/rules) said the house ignored payments below the minimum, played only the maximum for oversized transfers and returned the excess on wins. On [3 June 2020](https://www.reddit.com/r/btc/comments/gw4ryd/) the operator said it had extended the return of the excess to losses. The operator and the player both reported a later reimbursement in the first case. Their linked [transaction](https://explorer.bitcoin.com/bch/tx/ba81d3438891677c6c9ec9c235a780aa6cdfc51f155f4a83ef8d465dcaaaa777) redirects to an explorer homepage. The [subsequent chain check](../chain/reimbursements.csv) links a separate transfer on 3 June to this game. The game record still reports a zero refund at settlement.

The records for the [first game](https://www.satoshidice.com/api/game?id=946144) and the [second game](https://www.satoshidice.com/api/game?id=982652) distinguish `betAmount`, `refunded` and `payout`. The chain amounts come from the current BCH ledger (`bch-fairness-wager-events.parquet`), joined by deposit hash and output number. Its `stake_sats` field records the full transfer for both examples. The outcome labels agree with the rolls. These cases distinguish the amount sent, the stake accepted and money returned later. They do not measure how many wagers in the full ledger are affected. In particular, the two bets were on different games and do not by themselves establish a betting sequence.

### Which rule changed, and when?

| Evidence | What it establishes |
|---|---|
| 7 and [22 September 2017](https://bitcointalk.org/index.php?topic=77870.msg22094743#msg22094743) | The first recorded BCH wager is in block 485147 on 7 September at 06:46:48. The announcement followed on 22 September. |
| [January 2018 examples](https://bitcointalk.org/index.php?topic=77870.msg29171582#msg29171582) | In archived game 138258, 0.0005 BCH won 0.50687 BCH at 1013.74×. The later 0.01 BCH minimum cannot describe this game. |
| [6 February 2019](../bch-rule-reconstruction/rule_transition_brackets.parquet) | The original and intermediate menus are observed at blocks 568537 and 568542. There are no accepted target payments between them. |
| [16 April 2019](https://bitcointalk.org/index.php?topic=77870.msg50629658#msg50629658) | The operator acknowledged that the interface reversed the 3× and 1.33× options and offered compensation. Separately, games [549130](https://www.satoshidice.com/api/game?id=549130) and [549131](https://www.satoshidice.com/api/game?id=549131) bracket the switch to the one-percent menu at 03:00:32 and 03:00:47. The block contains both sets of terms. |
| [4 May 2019](https://bitcointalk.org/index.php?topic=77870.msg50894738#msg50894738) | The service assigns the daily secret at first processing. Outages can delay processing beyond broadcast. The block date is a proxy. |
| [4 August 2019](https://www.reddit.com/r/btc/comments/clr0sj/) and [9 June 2020](https://www.reddit.com/r/btc/comments/gzd6sh/) | The operator described pauses after chains of 25 and later 50 unconfirmed transactions. Those limits can interrupt repeat play. They are distinct from a limit on the stake. |
| [24 March 2020](https://www.reddit.com/r/Bitcoincash/comments/fnwdou/) | A player described the 25× game with threshold 2596. The menu agrees. The claim of manipulation is unsupported by this observation. |
| [24 March](https://web.archive.org/web/20200324001220id_/https://satoshidice.com/api/gamerules) to [24 June 2020](https://web.archive.org/web/20200624015250id_/https://satoshidice.com/api/gamerules) | The minimum fell from 0.01 to 0.001 BCH. All eleven maxima fell tenfold. The two games above establish the smaller caps for two addresses in May. Neither these games nor the 3 June announcement dates the full menu change. |
| [20 July 2021](../bch-rule-reconstruction/game_rule_observations.parquet) | Game [5655540](https://www.satoshidice.com/api/game?id=5655540) at 10:01:51 and game [5655656](https://www.satoshidice.com/api/game?id=5655656) at 10:04:08 bracket the switch to the three-percent menu. The surrounding blocks are 697086 and 697088. The intervening block has no accepted target payment. |
| [12 August 2021 on r/Bitcoincash](https://www.reddit.com/r/Bitcoincash/comments/p38u0b/) and [r/btc](https://www.reddit.com/r/btc/comments/p38qfg/) | The same author reported the July change twice. The service records corroborate the date. The two posts are one witness and supply no proof of motive. |
| [July and August 2025](https://bitcointalk.org/index.php?topic=5551174.0) | Each of 11 selected bets received an extra 0.02 BCH in a separate transaction to the announced address. Four underlying rolls lost. Game [9008061](cache/game-9008061.json) is an [explicit example](https://bitcointalk.org/index.php?topic=5551174.msg65633631#msg65633631). |
| [8 October 2025](https://bitcointalk.org/index.php?topic=5551174.msg65896829#msg65896829) | A new campaign offered 50 prizes worth USD 5 each in BCH to either winning or losing entrants. This is an announcement. No count of actual October payments is inferred. |

### Published limits and thresholds

The two comparisons use the [complete rule observations](../rule_observations.parquet). Amounts are BCH. The threshold is exclusive on a 16-bit roll. The left two numeric columns compare March and June 2020. The right two compare [25 June 2021](https://web.archive.org/web/20210625160249id_/https://satoshidice.com/api/gamerules) and [31 October 2021](https://web.archive.org/web/20211031151837id_/https://satoshidice.com/api/gamerules).

| Multiplier | Maximum March 2020 | Maximum June 2020 | Threshold June 2021 | Threshold October 2021 |
|---:|---:|---:|---:|---:|
| 1000 | 0.1 | 0.01 | 65 | 64 |
| 100 | 1 | 0.1 | 649 | 635 |
| 50 | 2 | 0.2 | 1298 | 1271 |
| 25 | 4 | 0.4 | 2596 | 2542 |
| 10 | 10 | 1 | 6488 | 6356 |
| 3 | 35 | 3.5 | 21627 | 21189 |
| 2 | 50 | 5 | 32440 | 31784 |
| 1.5 | 75 | 7.5 | 43253 | 42379 |
| 1.33 | 75 | 7.5 | 48782 | 47796 |
| 1.1 | 100 | 10 | 58982 | 57789 |
| 1.05 | 100 | 10 | 61790 | 60541 |

All eleven thresholds fell in 2021 while the multipliers and stake limits stayed the same across those two snapshots. The nominal regime names describe ranges of house edges. The actual probability at a given address is the threshold divided by 65,536. In particular, a 25× win still paid 25 times the accepted stake as its winning probability fell from \(2596/65536\) to \(2542/65536\).

## Bitcoin

### What the same stake bought

For a 1,000,000-satoshi wager at threshold 32,768 the probability of winning is one half. The saved returns (`outcomes.parquet`) show the following recurring amounts above the stake. Each date range is the span between the first and last observed wager with that exact payment, including both endpoints. These are examples from the original audit, not fitted periods or classifications. The counts include every eligible payment of the specified amount for that one stake and address.

| First and last observation | Return in satoshis | Count | Announcement or interpretation |
|---|---:|---:|---|
| 24 Apr to 11 May 2012 | 1,983,642 | 622 | [Early menu](https://bitcointalk.org/index.php?topic=77870.msg885046#msg885046) with 0.818% advertised edge |
| 11 to 17 May 2012 | 1,980,000 | 5,107 | [1%](https://bitcointalk.org/index.php?topic=77870.msg894935#msg894935) |
| 17 May 2012 | 1,910,000 | 141 | Short-lived amount near the [1.5% announcement](https://bitcointalk.org/index.php?topic=77870.msg906438#msg906438) |
| 16 May to 22 Jun 2012 | 1,915,000 | 7,049 | 1.965 times stake less 50,000, consistent with the [contemporaneous example](https://bitcointalk.org/index.php?topic=77870.msg948500#msg948500) |
| 22 Jun to 14 Jul 2012 | 1,885,000 | 924 | [Temporary 3%](https://bitcointalk.org/index.php?topic=77870.msg982043#msg982043) |
| 14 Jul 2012 to 8 Mar 2013 | 1,907,000 | 40,125 | [1.9%](https://bitcointalk.org/index.php?topic=77870.msg1030549#msg1030549), consistent with 50,000 deducted |
| 8 Mar 2013 to 10 May 2014 | 1,957,000 | 54,826 | Consistent with no deduction, also [observed by a player](https://bitcointalk.org/index.php?topic=77870.msg1743990#msg1743990) |
| 10 May 2014 to 16 May 2016 | 1,947,000 | 3,575 | Consistent with 10,000 deducted, [announced on 24 May 2014](https://bitcointalk.org/index.php?topic=77870.msg6914604#msg6914604) |

A 16 May observation predates the 17 May post. In block 224761 there are ten returns of 1,907,000 and five of 1,957,000 for this same bet. These overlaps preclude interpreting a forum timestamp or a block number as a universal switch. The last row ends when this particular combination of stake, address and payout was last observed. The [last ordinary response across all addresses](../btc-settlement-end-20261215/README.md) was on 4 June 2016.

The operator's stated house edge is distinct from the total deduction from a bettor. In the [24 May 2012 explanation](https://bitcointalk.org/index.php?topic=77870.msg920145#msg920145), losses returned 0.005 of stake less 50,000 satoshis with a one-satoshi minimum. On 8 May 2013 an [upgrade](https://bitcointalk.org/index.php?topic=77870.msg2074517#msg2074517) was announced. Between 8 May and 20 June the ledger contains 91,881 individual returns of exactly 5,430 satoshis. Where an independent roll was available, 90,935 were losses and one was a win. The other 945 have no independent result. The first 5,460 payment above the gross 0.005 loss amount occurs in block 242461, one block before the last 5,430. No public numerical instruction fixing that change was found.

### Scope and provenance

The [original discussion](https://bitcointalk.org/index.php?topic=77870.0) is indexed in [index.tsv](cache/index.tsv). It contains all 5,435 accessible posts across 272 pages, dated 24 April 2012 through 21 July 2025. The [successor](https://bitcointalk.org/index.php?topic=5551174.0) adds [12 posts](cache/5551174.tsv) through 8 October 2025. All 5,447 message IDs are unique. Numbers run consecutively in both topics. The public indexes contain post numbers, dates and links. The source manifest lists each captured page and digest.

The two indexes include 770 posts by the founder, developer and service accounts evoorhees, fireduck, SatoshiDICE_PR, SatoshiDICE_Kat, SDice_CTO and Randian Hero. The chronology selects material concerning play, payment, verification, service availability, ownership and changes in data coverage. It includes 137 posts from the original thread, all 12 successor posts, nine Reddit records, and related official, archival and transaction evidence. It omits routine support exchanges and repeated advertisements. The official and community categories identify the source of a claim, without endorsing its accuracy.

The [operator's posts](https://www.reddit.com/user/SatoshiDiceCash/submitted/) and [comments](https://www.reddit.com/user/SatoshiDiceCash/comments/) were checked alongside r/btc and r/Bitcoincash. A dedicated r/SatoshiDice page was inaccessible. Public search cannot recover every deleted post or historical edit. Cross-posts remain separate source links. Of 12 complete menus, eleven were archived and one was captured on 5 August 2026. All 132 address observations have matching source hashes. A May 2020 error response supplies no menu, and a missing field does not imply a zero value.

Neon searched for early operator statements. The Antigravity research task followed later BTC notices. Claude in Antigravity compared archived BCH menus. The full forum index, official records and direct payment checks supply the evidence reported here. Where a worker could not retrieve a source, its description was not taken as evidence.

### Acquisition and indexing

The collection programs are collect.cpp, index.cpp and linked.cpp. The indexer reads the full cached HTML. Public indexes preserve the links, posting dates and identifiers without reproducing forum posts. The game lookups retain the payment fields. The two 404 responses record unavailable games.
