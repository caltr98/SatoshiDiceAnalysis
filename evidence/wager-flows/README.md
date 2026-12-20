# Sources of stakes and destinations of payouts

The [supplementary pipeline diagram](data-pipeline.pdf) distinguishes the two uses of transaction data. The main analysis groups addresses by common inputs to reconstruct a player's sequence of bets. For [Figure 1](wager-flows.pdf), we also used public address labels to identify services that supplied funds or received payouts. The [editable diagram](data-pipeline.drawio) and [bibliography](sources.bib) accompany these figures.

## Transactions covered by Figure 1

We traced 7,083,086 transactions containing 10,729,243 bets through BTC block 478,558 and BCH block 980,113. The [controls](controls.csv) give the input counts and satoshi totals.

| Chain | Bets | Known stakes | Betting transactions | Inputs | Ordinary payment outputs | Spent payment outputs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BTC | 6,356,403 | 6,356,403 | 5,285,321 | 10,918,682 | 6,356,403 | 6,008,002 |
| BCH | 4,372,840 | 4,372,822 | 1,797,765 | 2,479,899 | 1,076,348 | 1,075,598 |

### Sources of stakes

For each betting transaction we distributed its total known stake among the input sources in proportion to their input values. The left panel covers 4,396,771.55273845 BTC and 257,818.76620626 BCH. It includes 119.22874288 BCH staked on 5,167 bets whose financial result was unknown. The turnover table excludes those bets. A further 18 BCH bets have unknown stakes.

Of 179 BCH outputs combining a payout and another payment, players spent 143 on further bets. We attributed only the ordinary payout component to SatoshiDice and left the remainder unresolved.

### Destinations of payouts

We grouped spent ordinary payments by their first spending transaction. For each such transaction we assigned each destination a share of its output value equal to the share of the inputs supplied by ordinary payouts. This includes transactions funded by multiple inputs. It excludes unspent payouts and the share used to pay transaction fees. The first payment on each of 26 twice-paid BCH wins represents the prize.

| Chain | Prior payouts as a share of stakes | Feasible range | Spent payouts returning to SatoshiDice after fees | Feasible range |
| --- | ---: | ---: | ---: | ---: |
| BTC | 48.76% | 47.05% to 50.77% | 50.10% | 48.39% to 52.12% |
| BCH | 36.34% | 33.43% to 39.38% | 37.15% | 34.18% to 40.26% |

The [bounds](bounds.csv) allow different allocations of each input while preserving transaction totals. Each category has its own feasible range. The ten disputed receipts change neither the known stakes nor the identifiable ordinary prizes.

## Address labels

We mapped the reviewed version 7 address attributions to the current common-input clusters and used the corresponding service map. We left conflicting or quarantined service attributions unresolved. For this analysis, clusters with evidence of a common operator could be grouped under one service. An address listed for a particular purpose, such as a donation address, need not identify the operator of every address in its cluster. The service map was separate from the common-input clusters used to identify players.

| Source | Evidence used |
| --- | --- |
| [WalletExplorer](https://www.walletexplorer.com/info) | Wallet names for seed addresses and the reported BTC payment amounts used to identify bettor payouts. |
| [GraphSense TagPacks](https://github.com/graphsense/graphsense-tagpacks/tree/921ae2ba98fe9f4050f46c80583cd4b98ced1042) and [ActorPack](https://github.com/graphsense/graphsense-tagpacks/blob/921ae2ba98fe9f4050f46c80583cd4b98ced1042/actors/graphsense.actorpack.yaml) | Address tags and the actors associated with them. |
| [Blockchain.com labels collected by Jasontth](https://github.com/Jasontth/crypto_label/blob/915db54ef2666ec3a9d215abb2eee17701952814/BTC_ETH_BCH.json) and [Blockchain.info tags](https://web.archive.org/web/20170222102843/http://blockchain.info/tags?offset=800) | Historical address labels, including the capture of 22 February 2017. |
| Exchange disclosures | Bitfinex, CoinSwitch, HTX, OKX and Unocoin published addresses or proof-of-reserves records. |
| Public lists and project disclosures | The US Treasury sanctions list and BCH project sites, software repositories and fundraising pages supplied evidence about individual addresses. Inclusion on a list alone does not establish ownership of a cluster. |

The [source register](disclosures.csv) gives the original links, retrieval dates and SHA-256 checksums for the exchange, public-list and project records. Each row describes a source used in one blockchain's review. A document used for both blockchains appears twice. We kept 3,915 of 3,916 candidate address records after review. One BTC record required further verification.

GraphSense supplied 499,344 normalized claims, the Blockchain.com sources supplied 15,444 and the additional reviewed records supplied 7,288, including both direct address evidence and proposed actor associations. The total of 522,076 counts claims. An address can occur in multiple claims. WalletExplorer seed lookups were recorded separately.

## Reproduction and checks

Run `python build_wager_flows.py` from this directory with NumPy and Matplotlib installed. The [plotter](build_wager_flows.py) reads [wager-flows.csv](wager-flows.csv). Proportional allocations on either side can be fractional satoshis. [Figure inputs](figure-inputs.csv) gives file sizes and SHA-256 checksums.

The [current analysis](../journal-results/reference-order/code/flows/) includes the transaction queries, the derivation of the bounds and the integer allocation checks. Rebuilding the transaction inputs requires private records. The [earlier single-input queries](archive-single-input/) and coverage tables describe the previous figure.
