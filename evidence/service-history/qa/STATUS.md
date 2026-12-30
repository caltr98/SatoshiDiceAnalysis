# Reconstruction checkpoints, 15 December 2026

This note describes the inputs and checks at this stage of reconstruction. See the [history overview](../README.md) for the order of the studies and the current tables.

* BTC source. The remote scan succeeded on the server after identifying two more source rows than numeric identifier slots. All address-linked inputs resolve. The scan log (`chain.log`) covers 778,613,440 source rows through block 762260 and 6,421,710 target outputs. Local and remote SHA-256 agree. The comparison population stays fixed. The 325 single-target outputs in the ten sweeps include 323 originals and two further 32-satoshi outputs in block 215107. Only 169 previously counted losses are affected.
* Monetary checks. The first run (`matches.parquet`) and additional candidate (`alternative.parquet`) cover 4,828,612 attributable returns. [Integer](arithmetic.txt) and [floating-point](arithmetic-floats.txt) checks passed independently. The [additional comparison](alternative.csv) reproduces 116 new discovery returns and 103 in the check data. The remaining 14 original amounts sum multiple recipient outputs.
* Independent [roll reconstruction](../protocol/QA.md), [limits](../limits/QA.md) and [cached BCH review](../bch/QA.md) passed. Three more BTC rolls, two May 2020 capped games, a 26.98 BCH later payment and 85 mixed-block overrides were checked. The updated [BCH register](../register/bch-rules.csv) predates the linked API reconciliation.

## Checkpoint at 17:38 UTC

The [BTC findings](BTC.md) cover the full chain scan, [original sample](btc-previously-accepted.csv), both clocks and a second implementation of the roll check on the server. The full outpoint table (`btc-outpoints.parquet`) has matching local and server SHA-256 digests. The [register](../register/historical-rules.csv) holds the documented and reconstructed history, including six archived fee descriptions. The [two reimbursement checks](bch-repayment-links.csv) distinguish one confirmed game from a second candidate without a cached ID. [Game 2355](bch-game-claims.csv) has a separate payment matching the operator claim.

## Checkpoint at 18:26 UTC

The [45 BTC checks](checked-btc.csv) pass, including the [169 swept deposits](btc-swept-losses.csv), [47 reversals](btc-reversals.csv) and [paired dates](btc-date-pairs.csv). The [earlier BCH check](bch-early-keys.csv) matches all 2,657,962 spent amounts through block 845676. The [October transfer check](bch-prize-funding.csv) establishes a common chain of payments and evidence of prior wagers at the first output address on each payment. These game identities remain unresolved.

The integrated register driver read the linked evidence during export and checked every field. See the [reproduction guide](../REPRODUCE.md).

The [linked game checks](../bch/linked-guide.md) and [64 BCH checks](checked-bch.csv) record the completed comparison.
