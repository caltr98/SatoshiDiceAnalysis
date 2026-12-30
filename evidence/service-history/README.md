# Historical reconstruction of SatoshiDice

This collection documents how SatoshiDice operated on Bitcoin (BTC) and Bitcoin Cash (BCH) between 2012 and 2026. A transfer to a betting address records the amount a player sent. Depending on the rules then in force, the house could reject it, accept it in full or cap the stake. The records below distinguish the accepted stake, the ordinary payment, the refund at settlement and any later reimbursement.

## Where to start

| Reader's question | Evidence |
| --- | --- |
| What changed, and when? | The [199-entry chronology](chronology.csv) supports Table 1. Its source, applicability and evidence columns distinguish an announcement date from an observed change. |
| Which rules applied to a game? | The [combined register](register/historical-rules.csv) contains 2,122 records. Each entry gives the chain, rule component, evidence status, relevant dates or heights and source. See the [BTC guide](register/btc-guide.md) and [BCH guide](register/bch-guide.md). |
| How can I trace an entry to a source? | The [capture inventory](raw/manifest.csv) identifies 487 saved sources and lookups by URL, byte count and original SHA-256 digest. The [forum indexes](announcements/README.md) link to 5,447 posts. The [bibliography](sources.bib) lists sources for the service history. |
| How did betting limits change? | The [limit reconstruction](limits/README.md) gives the [dated menus](limits/captured-menus-usd.csv), [daily dollar limits](limits/daily-limits-usd.csv), historical minimum and maximum comparisons, and the final schedules in native units. |
| How were bets counted? | [Table 3](table3.csv) reproduces the manuscript's classification of betting outputs. The [comparison across versions](payment-combined/README.md) explains the differences from the two earlier counts. |
| What checks and code are available? | The [methods and inputs](REPRODUCE.md), [45 BTC checks](qa/checked-btc.csv), [64 BCH checks](qa/checked-bch.csv) and [limit files](limits/) document each stage. The [source checksums](source-checksums.csv) cover 31 limit files and 12 earlier payment tables. The [file digests](SHA256SUMS) cover this public directory. |

## A payment that included a refund

On 29 May 2020 a player sent the equivalent of $4,767.04 in [game 982652](announcements/cache/game-982652.json). The house accepted $1,787.64, paid $2,681.46 on the win and returned the remaining $2,979.40. Counting the whole payment as winnings would include the player's own excess funds. The [dated observations](limits/observations-usd.csv) use that day's exchange rate.

[Game 946144](announcements/cache/game-946144.json) illustrates a different case. The player lost and the service recorded no excess refund at settlement. A [separate transaction](chain/reimbursements.csv) on 3 June returned most of the excess. The [settlement checks](bch/QA.md) document the remaining difference. The original game record and the later transfer answer different questions.

## Reading the evidence

Read each rule's time basis before using its dates. A post dates a statement, a capture dates a displayed menu, and a block dates an observation. An interval can bracket a change without identifying its exact time. In the combined register, 283 entries are documented, 1,338 observed, 88 inferred and 413 unresolved. A single event can support more than one component. Count deposits by chain, transaction identifier and output index.

The [BTC register](register/btc-rules.csv) covers 27 addresses. The [payment markers](register/btc-markers.csv), [runs](register/btc-runs.csv), [boundary blocks](register/btc-boundary-blocks.csv) and [block aggregates](register/btc-blocks.parquet) show how the payment rules were dated. The [settlement investigation](btc-settlement-end-20261215/README.md) dates the last supported ordinary settlement to 4 June 2016. The [ten consolidations](btc-2017-consolidation.csv) in June 2017 combined older outputs. The [early 2014 to 2017 scan](historical-service-2014-2017/README.md) predates that finding.

The [BCH menus](bch/bch-menu.csv) contain 143 address observations from 13 captures. The [four rule sets](bch/bch-epochs.csv) and [three transitions](bch/bch-transitions.csv) distinguish the advertised terms from [game-specific overrides](bch/bch-overrides.csv). The [initial BCH register](register/bch-rules.csv) has 330 records. The combined register adds 38 records from linked payments and corrects one campaign description. The [BCH guide](register/bch-guide.md) identifies the affected record and operator post.

The original 196-entry [notice collection](announcements/announcements.csv), [early BCH calibration](bch-rule-reconstruction/README.md), [BTC payment comparison](btc-multiplier-audit/README.md) and [linked game checks](bch/linked-guide.md) are preserved as stages of the investigation. Use the 199-entry chronology, the combined register and the final schedules above for the journal analysis.

## Source and file conventions

The capture inventory distinguishes original payloads, decoded or reduced records and pages available through a source link. Original digests refer to the captured bytes. The digests in SHA256SUMS refer to the files distributed here. The original parser marked 48 compressed responses as invalid JSON. Decoding 30 Brotli and 18 gzip responses recovered the stored JSON. These copies preserve the evidence without changing the tables used in the paper.

The [source map](register/sources.csv) resolves paths in the combined register. For the four records based on the private payment ledger, it points to the corresponding public summaries. The full wager ledgers, internal wallet and address mappings, and full copies of third-party pages are outside this directory. The public records retain the transaction and game references needed to check the examples.

## Ownership and sources for the paper

Table 1 distinguishes the sale of the business from the reported sale of the domain. The [July 2013 announcement](https://bitcointalk.org/index.php?topic=101902.msg2751536) and [SEC order](https://www.sec.gov/files/litigation/admin/2014/33-9592.pdf) document a business sale. In September 2017 the [operator announced new ownership](https://bitcointalk.org/index.php?topic=77870.msg21460654). A [community report](https://bitcointalk.org/index.php?topic=77870.msg22044875) describes a domain sale, while a [spokesperson suggested repossession](https://bitcointalk.org/index.php?topic=77870.msg21485128). September dates the reports. The exact transfer date and terms remain unknown.

The [archived FAQ](https://web.archive.org/web/20150814054105id_/https://satoshidice.com/faq/) explains why Classic required confirmation by August 2015. The [June 2016 notice](https://bitcointalk.org/index.php?topic=77870.msg15142135) confirms suspension. The [BCH announcement](https://bitcointalk.org/index.php?topic=77870.msg22094743) followed the first observed BCH bet.

For the estimate of up to 80% of transactions, see [Böhme, Christin, Edelman and Moore (2015), p. 224](https://doi.org/10.1257/jep.29.2.213). [Badev and Chen (2014), Figure 13](https://www.federalreserve.gov/econresdata/feds/2014/files/2014104pap.pdf) separately compare transaction volumes. The [source list](sources.bib) gives the paper's citations for service history. See [Table 3](table3.csv) for the classification of betting outputs.
