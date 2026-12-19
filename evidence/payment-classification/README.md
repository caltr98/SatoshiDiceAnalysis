# Reproducing the wager reconstruction table

Run the following command in this directory using DuckDB 1.5.5 or a compatible version.

~~~sh
duckdb :memory: < table2.sql
~~~

The query reads only the aggregate CSV files here, checks the counts and payment totals, and writes [table2.csv](table2.csv). Each row corresponds to a column in the paper. Within each chain, false means one betting output in the transaction and true means several. Change outputs and other non-betting outputs do not affect this distinction.

## Corrections to the original census

BTC outcomes follow the observed payment whenever the historical payment rules and applicable multipliers imply a unique outcome. The diagnostic flag `roll_disagreement` is retained. The corrected census includes 7,493 additional wins and 7,796 additional losses among existing wagers. No BTC payments or stakes changed. Run [BTC-decisions.sql](BTC-decisions.sql) from the private reconstruction root to check every outcome against its payment label and reproduce [BTC-decisions.csv](BTC-decisions.csv).

The BCH input summaries below describe the original ledger. After checking those summaries, the query applies [BCH-changes.csv](BCH-changes.csv). Reproducing the draw identified 13,144 further losses in multi-output transactions. Of 367 single-output wins with a payment below the posted prize, 291 matched a lower multiplier and 74 implied a capped stake and refund. Two stakes remain unknown. The 365 payment corrections add no wagers and no wins. The resulting 76 single-output wins with refunds include two documented cases and 74 inferred cases.

Maintainers can regenerate the corrections with [BCH-changes.sql](BCH-changes.sql) using the original ledger under baseline/ledger and the revised ledger under ledger. The two versions have the same betting output keys. The net change column sums differences in observed net amounts, treating missing entries as absent from the sum.

## Counting rules

The unit is one betting output identified by chain, transaction identifier and output index. Each counts once. Multiple bets sent together can have different outcomes. Neither the order of bets nor the player's strategy affects this table.

* Panel A starts with all outputs sent to betting addresses. Played bets plus outputs not established as played equal this total. The latter include unresolved deposits and exclusions under the historical rules. They do not all represent rejected bets. Wins, losses and unresolved outcomes sum to played bets.
* Panel B counts recorded components on played bets. An immediate excess refund returns the part of a deposit above the accepted stake. A later reimbursement is counted separately. A promotional award is separate from the ordinary prize. The rows overlap, so adding them double counts some bets.
* The betting result equals the ordinary payment minus the accepted stake. Net transfers equal the ordinary payment plus identified refunds, reimbursements and awards minus the full amount sent. Unexplained amounts are kept separate. A missing outcome can coexist with a known payment.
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

The public query reproduces the table from aggregates. It cannot reconstruct private wagers. Maintainers with the complete historical ledgers can run [ledger-check.sql](ledger-check.sql) from the reconstruction root and compare table2-ledger.csv with table2.csv. The optional private query requires the original ledger files. The [service history](../service-history/) documents changes to the rules.
