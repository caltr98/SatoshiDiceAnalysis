# From the combined payment records to Table 3

[Table 3](../table3.csv) is a direct transcription of the two panels in the journal manuscript. The columns separate transactions with one betting output from those with two or more. An empty field denotes a dash in the manuscript. The payment features in the second panel can overlap.

The [BTC](../qa/BTC-scope.csv) and [BCH](../qa/BCH-scope.csv) wager summaries give the current totals of 6,356,403 and 4,372,830 bets. The difference between versions concerns BCH transactions with multiple betting outputs.

| Version | BCH bets with multiple outputs in the transaction | All BCH bets | Treatment of the payments |
| --- | ---: | ---: | --- |
| [Combined payment census](BCH-summary.csv) | 2,614,389 | 4,358,323 | The initial count preceded the later match of scheduled payments. |
| [Earlier public table](../../payment-classification/table2.csv) | 2,628,906 | 4,372,840 | The matching step added 14,507 scheduled wins and ten receipts above the amount sent that differed from the scheduled prize. |
| [Journal Table 3](../table3.csv) | 2,628,896 | 4,372,830 | The 14,507 scheduled wins remain. The ten other outputs are excluded. |

The number of single-output BCH bets is 1,743,934 in all three versions. The [earlier payment checks](../../payment-classification/README.md) also document corrections to the components of 365 single-output wins. Those corrections change payment amounts and labels without changing the number of accepted bets.

## Contents of this earlier stage

* [BTC addresses](BTC-addresses.csv) and [BCH addresses](BCH-addresses.csv) record coverage by game. The [BTC](BTC-ledger-bridge.csv) and [BCH](BCH-ledger-bridge.csv) comparisons track changes from the preceding ledger.
* [BCH rule assignments](BCH-rules.csv), [menu exceptions](BCH-menu-exceptions.csv) and [classification transitions](BCH-transitions.csv) preserve the evidence by rule and period.
* [Payment components](BCH-payment-components.csv), [excess amounts](BCH-excess.csv), [exceptions](BCH-exceptions.csv) and [reconciliation](BCH-reconciliation.csv) distinguish ordinary payments, refunds, reimbursements and awards.

The twelve CSV files in this folder preserve the combined stage. Use the linked journal table for the final counts.
