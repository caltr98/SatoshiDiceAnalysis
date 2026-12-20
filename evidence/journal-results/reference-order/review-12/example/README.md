# A public matching check

Run `bash check.sh` here with GNU C++17, OpenMP and Boost headers. The test compiles the released reference matcher and compares its output with [the expected links](expected.csv). It needs no ledger or service access.

The [fixture](bets.txt) contains six fictional betting outputs. The columns in order are cluster, transaction rank, bet identifier, output index, betting address code, accepted stake in satoshis, multiplier numerator and denominator, and outcome (zero for a loss and one for a win). The player makes two simultaneous bets in each transaction. The wallet reverses the order of the addresses in the middle transaction.

| Transaction | First output | Second output |
| --- | --- | --- |
| 1 | 101 at address 1, stake 100, multiplier 2, loss | 102 at address 2, stake 50, multiplier 3, loss |
| 2 | 103 at address 2, stake 75, multiplier 3, win | 104 at address 1, stake 200, multiplier 2, win |
| 3 | 105 at address 1, stake 100, multiplier 2, win | 106 at address 2, stake 50, multiplier 3, win |

Martingale (rule 2) links 101 to 104 to 105 and 102 to 103 to 106. At multiplier 3 a losing stake of 50 calls for 75. D'Alembert (rule 3) would require 100 at that address. Its same-address priority selects 101, 104 and 105. Flat Betting (rule 1) has no eligible pair. These are candidate links. The separate raise certification and payment checks use the chain dependencies and ledger described in the [full procedure](../../code/REPRODUCE.md).
