# Sources of stakes and destinations of payouts

[Figure 1](data-pipeline.pdf) distinguishes the two uses of transaction data. The main analysis groups addresses by common inputs to reconstruct a player's sequence of bets. For [Figure 4](wager-flows.pdf), we also used public address labels to identify services that supplied funds or received payouts. The [editable diagram](data-pipeline.drawio) and [bibliography](sources.bib) accompany these figures.

## Transactions covered by Figure 4

We traced the inputs of all 7,079,784 transactions containing the 10,727,870 bets in the [journal results](../journal-results/). We followed BTC through block 478,558 and BCH through block 980,113.

| Blockchain | Bets | Bets with known stakes | Wager transactions | Distinct inputs | Distinct payout outputs | Payouts in the right panel |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BTC | 6,356,403 | 6,356,403 | 5,285,321 | 10,918,682 | 6,356,403 | 1,167,468 |
| BCH | 4,371,467 | 4,371,459 | 1,794,463 | 2,465,052 | 1,061,801 | 338,903 |

### Sources of stakes

We identified each bet by blockchain, transaction and output index. We summed the accepted stakes in each transaction before assigning each input its share of the sum in proportion to its value. This counts an input once even when a transaction places several bets. An input that spends a previous SatoshiDice payout identifies funds wagered again. The 36 BCH inputs that spent pre-fork payouts contribute to BCH funding. The original payouts appear only in the BTC payout count.

The left panel covers 4,396,771.55273845 BTC and 257,641.44254994 BCH. The BCH total includes 119.30137728 BCH staked on 5,207 bets whose ordinary payment was unknown. The turnover table requires a known net result, so it excludes those bets. Eight more bets had unknown stakes. They contribute to the wager count only.

### Destinations of payouts

We matched each positive ordinary payment to a distinct physical output by blockchain, transaction and output index. Ordinary payments include the small amounts returned on losing BTC bets. Refunds, reimbursements and promotional awards do not increase the ordinary payment. The ledger records these transfers separately in the [payment classification](../payment-classification/).

On BCH, 78 outputs included a refund and 101 carried an additional amount. Players reused 143 of these 179 outputs in betting transactions. We assigned only the ordinary payment component to earlier SatoshiDice payouts and counted the remainder as unresolved when allocating stakes. We excluded all 179 mixed outputs from the destination shares.

We traced a payout to the outputs of its first spend only when the payout supplied the entire input value. The denominator is the sum of those outputs after fees, including transfers to unknown recipients. A spend can create several outputs. Each enters the sum once. “Same cluster” compares the destination with the address cluster that received the payout. The two sides of the figure answer different questions and their totals cannot be added.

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

Run `python build_wager_flows.py` in this directory with NumPy and Matplotlib installed. The [plotting script](build_wager_flows.py) reads [wager-flows.csv](wager-flows.csv). Funding amounts are proportional estimates in satoshis and can have fractional parts. Destination amounts are integer satoshis. Each percentage uses the total for its own blockchain and side.

* [Controls](controls.csv) compare the counts of bets, inputs and payments with the distinct keys and give the totals in satoshis.
* [Coverage](coverage.csv) partitions payouts into mutually exclusive groups. Only the rows labelled `single_input` enter the right panel. The destination and fee columns for mixed outputs describe the whole physical transfer.
* [Components](components.csv) splits the mixed BCH outputs into ordinary payments and other amounts before allocation to stakes.
* [Checksums](figure-inputs.csv) identify the four aggregate files.

The [BTC query](BTC-flows.sql) and [BCH query](BCH-flows.sql) document the calculation on the private tables. Each query runs in its own DuckDB session. The chain-specific tables contain the wager totals per transaction (users), transaction inputs (inputs), funding transactions (sources), address clusters (nodes), physical payouts (paid), first spends (spend) and their output values (dest). The service map (meta) supplies reviewed labels. For BCH the pre-fork transaction map (pref.csv) links transaction hashes to BTC transaction identifiers. The [grouping script](group_flows.py) combines the two funding and two destination summaries into the plot data. Rebuilding these summaries requires the private transaction records. The public aggregates suffice to reproduce the figure.
