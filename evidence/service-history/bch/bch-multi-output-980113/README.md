# BCH multiple-output census

This note describes the inputs and checks at this stage of reconstruction. See the [history overview](../../README.md) for the order of the studies and the current tables.

The census covers the 55,120 BCH transactions with 2,756,803 distinct betting outputs excluded from the single-output ledger. The original ledger stays unchanged.

## Collection and verification

Run collect.py from this directory in the project's Windows Python environment. It checks the source population and reuses complete local captures before sending rate-limited requests. Each transaction has one record in raw named by its hash. The digest covers the original JSON body. Existing records remain in place on restart. The collector reports access restrictions in collect.log and does not bypass them.

After collection, audit.py requires an exact match between the input transaction inventory and the raw filenames. It checks the response digests and combines the API evidence with the archived official games and cached rule lookups. The two ambiguous-response caches have identical content and are read once. The historical game log sometimes omits the refund field. An omitted archive refund is treated as zero only for validation against an exact stake match. A discrepancy goes to review. Each historical rule interval includes its lower bound and excludes its upper bound. No candidate lies in the transition block 578470. Block years come from the matching deposit's BCH block timestamp.

## Reading the results

* output-audit.parquet contains one row per txid and output index. The record_id joins them with a colon. The source and issues fields explain which evidence was available.
* transaction-audit.parquet compares the expected indices with the API response. A transaction can have partial coverage and individually verified games.
* summary.csv reports totals and individual classifications for all outputs and by year, address, number of betting outputs in the transaction and API status. Transactions that span classes or addresses appear in each applicable row. Use the total row for distinct counts. All financial amounts are integer satoshis.

Processed means a consistent first-party game record including a valid roll, outcome, stake and applicable rule. Partial wins and losses count the executed amount separately from the refund. Rejected bets, missing evidence, inconsistencies and malformed responses stay outside that count. Empty responses can coexist with historical proof of execution. A winning game reported by SatoshiDice does not by itself establish on-chain payment. Financial reconciliation and behavioural ordering are separate from this census.

## Integrity checks

The audit checks every candidate against the original outpoint, height, address, stake and transaction size. The full inventory has 1,869,741,151,540 deposited satoshis. Each game ID can count toward execution at most once. The output and transaction files must reconcile to the complete input population. A successful audit prints “audit complete” after those checks.
