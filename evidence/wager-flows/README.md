# Sources of stakes and destinations of payouts

[Figure 1](data-pipeline.pdf) distinguishes the two uses of transaction data. The main analysis groups addresses by common inputs to reconstruct a player's sequence of bets. For [Figure 4](wager-flows.pdf), we also used public address labels to identify services that supplied funds or received payouts. The [editable diagram](data-pipeline.drawio) and [bibliography](sources.bib) accompany these figures.

## Transactions covered by Figure 4

We completed this tracing on 26 August 2026. That date records when we followed the transactions through the blockchains. The bets span earlier years. The tracing predates the expanded wager ledgers in the [journal results](../journal-results/).

| Blockchain | Bets with traced inputs | Payout outputs examined |
| --- | ---: | ---: |
| BTC | 4,783,828 | 4,766,590 |
| BCH | 1,729,770 | 631,056 |

On the left, each input contributes to the stake in proportion to its share of total input value. An exact match to an earlier SatoshiDice payout identifies funds wagered again. The percentages refer to the total stake on each blockchain, including the share whose origin we could not identify.

On the right, we followed each spent payout to the transaction that spent it. We attributed the values of the resulting outputs to the payout only when it was the sole input. We therefore excluded unspent payouts and spends with multiple inputs from this panel. The percentages refer to the sum of the traced output values on each blockchain. A payout can fund several outputs.

## Address labels

The tracing used the reviewed version 7 address attributions and the corresponding service map. For this analysis, clusters with evidence of a common operator could be grouped under one service. An address listed for a particular purpose, such as a donation address, need not identify the operator of every address in its cluster. The service map was separate from the common-input clusters used to identify players.

| Source | Evidence used |
| --- | --- |
| [WalletExplorer](https://www.walletexplorer.com/info) | Wallet names for seed addresses and the reported BTC payment amounts used to identify bettor payouts. |
| [GraphSense TagPacks](https://github.com/graphsense/graphsense-tagpacks/tree/921ae2ba98fe9f4050f46c80583cd4b98ced1042) and [ActorPack](https://github.com/graphsense/graphsense-tagpacks/blob/921ae2ba98fe9f4050f46c80583cd4b98ced1042/actors/graphsense.actorpack.yaml) | Address tags and the actors associated with them. |
| [Blockchain.com labels collected by Jasontth](https://github.com/Jasontth/crypto_label/blob/915db54ef2666ec3a9d215abb2eee17701952814/BTC_ETH_BCH.json) and [Blockchain.info tags](https://web.archive.org/web/20170222102843/http://blockchain.info/tags?offset=800) | Historical address labels, including the capture of 22 February 2017. |
| Exchange disclosures | Bitfinex, CoinSwitch, HTX, OKX and Unocoin published addresses or proof-of-reserves records. |
| Public lists and project disclosures | The US Treasury sanctions list and BCH project sites, software repositories and fundraising pages supplied evidence about individual addresses. Inclusion on a list alone does not establish ownership of a cluster. |

The [source register](disclosures.csv) gives the original links, retrieval dates and SHA-256 checksums for the exchange, public-list and project records. Each row describes a source used in one blockchain's review. A document used for both blockchains appears twice. We kept 3,915 of 3,916 candidate address records after review. One BTC record required further verification.

GraphSense supplied 499,344 normalized claims, the Blockchain.com sources supplied 15,444 and the additional reviewed records supplied 7,288, including both direct address evidence and proposed actor associations. The total of 522,076 counts claims. An address can occur in multiple claims. WalletExplorer seed lookups were recorded separately.

We used the funding and payout destination summaries from the transaction tracing run. The [summary checksums](figure-inputs.csv) identify these files and the payout disposition summary used for the companion counts. The public register contains no individual wager histories.
