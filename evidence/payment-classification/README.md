# Earlier classification of betting outputs

For the version in the journal manuscript, use [Table 3](../service-history/table3.csv). The earlier query in this directory counted ten additional BCH payments as wins. Each exceeded the amount sent but differed from the scheduled prize. The journal excludes these outputs. The [comparison across versions](../service-history/payment-combined/README.md) shows where the counts differ.

## Reproducing the earlier table

Run the following command in this directory using DuckDB 1.5.5 or a compatible version.

~~~sh
duckdb :memory: < table2.sql
~~~

The query reads only the aggregate CSV files here, checks the counts and payment totals, and writes [table2.csv](table2.csv). Each row corresponds to a column in the paper. Within each chain, false means one betting output in the transaction and true means several. Change outputs and other non-betting outputs do not affect this distinction.

## Corrections to the original census

BTC outcomes follow the observed payment whenever the historical payment rules and applicable multipliers imply a unique outcome. The diagnostic flag `roll_disagreement` is retained. The corrected census includes 7,493 additional wins and 7,796 additional losses among existing wagers. No BTC payments or stakes changed. Run [BTC-decisions.sql](BTC-decisions.sql) from the private reconstruction root to check every outcome against its payment label and reproduce [BTC-decisions.csv](BTC-decisions.csv).

The BCH summaries preserve the original census. The query applies the 365 corrections to single-output bets from [BCH-changes.csv](BCH-changes.csv). Of 367 wins with a payment below the posted prize, 291 matched a lower multiplier and 74 implied a capped stake and refund. Two stakes remain unknown. The 76 single-output wins with refunds include two documented cases and 74 inferred cases.

The earlier reconstruction also added 13,144 losses from recomputed draws. The query here excludes that adjustment. Instead, the [payment matches](../journal-results/reference-order/results/qa/attribution.csv) recover 14,507 additional scheduled wins, ten off-schedule wins and the first payments on 40 previously recorded wins. For the ten off-schedule receipts the accepted stake and prize remain unknown. The [ledger totals](../journal-results/reference-order/results/qa/ledger.csv) give both computations. The [outpoint comparison](../journal-results/reference-order/results/flows/revised/BCH_ledger_bridge.csv) reconciles the changes to the earlier combined ledger.

The filename table2.csv is retained for existing links. The current manuscript reports the revised counts in Table 3. The [historical correction query](BCH-changes.sql) covers the earlier ledger comparison. The [reconstruction queries](../journal-results/reference-order/code/src/) start from the payment candidates and underlying chain records.

## Counting rules

The unit is one betting output identified by chain, transaction identifier and output index. Each counts once. Multiple bets sent together can have different outcomes. Neither the order of bets nor the player's strategy affects this table.

* Panel A starts with all outputs sent to betting addresses. Played bets plus outputs not established as played equal this total. The latter include unresolved deposits and exclusions under the historical rules. They do not all represent rejected bets. Wins, losses and unresolved outcomes sum to played bets.
* Panel B counts a refund once whether the player received it at settlement or later. A promotional award is separate from the ordinary prize. The rows overlap.
* The betting result equals the ordinary payment minus the accepted stake. For 26 wins, we took the first payment as the prize and recorded the second payment separately. The later transfers totalled 1.38625 BCH. The table counts known net transfers, including cases where we cannot split the amount received into a prize and refund.

* Empty BTC component cells are printed as dashes. The BTC reconstruction assigns zero to these fields by construction and cannot identify the components separately. A BCH zero means no case recorded in that category. It does not show that the full history of every transfer is known.

## Inputs and checks

The inputs are column extracts of the historical reconstruction used for the December 2026 journal revision, with BCH coverage through block 980113. They include no individual wager identifiers.

| File | Origin and role |
|---|---|
| BTC-population.csv and BCH-population.csv | Satoshi population summaries by transaction type. The all rows are control totals. |
| BTC-census.csv | Counts by prior inclusion, execution, multiplicity and reconstruction status from BTC-census-bridge. Includes outputs excluded from subsequent event ordering. |
| BCH-summary.csv and BCH-reconciliation.csv | Counts from the full BCH census and independent grouping by reconstruction status. Earlier labels are retained for comparison only. |
| BCH-components.csv | BCH-payment-components grouped by operator coverage and payment status. The prizes column counts promotional awards. |
| BCH-excess.csv | BCH-excess separates verified caps from conflicts and possible reimbursements. All monetary columns in the component, excess and reconciliation files are in satoshis. |
| BCH-refunds.csv | Counts by outcome with positive immediate refunds from recorded single-output games and the complete multi-output claims audit. |

For the seven originally documented capped single-output games, six had an immediate refund. One loss instead received a later reimbursement of 2,698,000,000 satoshis, leaving 799,768 satoshis unreimbursed. All 1,617 capped bets in multiple-output transactions had an immediate refund. The split between wins and losses was checked against the operator records. An operator record alone does not establish an independent on-chain payment match.

The public query reproduces the table from aggregates. It cannot reconstruct private wagers. Maintainers with the complete historical ledgers can run [ledger-check.sql](ledger-check.sql) from the reconstruction root and compare table2-ledger.csv with table2.csv. The optional private query requires the revised ledger files. The [service history](../service-history/) documents changes to the rules.
