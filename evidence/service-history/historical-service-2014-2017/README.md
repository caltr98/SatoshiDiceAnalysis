# SatoshiDice BTC service and verification evidence, 2014-2017

This July 2026 study used an earlier classification. Its 2017 candidate counts include later consolidations. The [settlement check](../btc-settlement-end-20261215/README.md) dates the last supported ordinary settlement to 4 June 2016.

Archived on 2026-07-29. This evidence package records the findings about
continued BTC blockchain wagers, the account/off-chain system, the classic
game's provably-fair commitments, and the later BTC-to-BCH service migration.

## Conclusions

### The early scan of BTC outputs

The early scan found transfers to the 27 published
classic SatoshiDice targets after the old analysis boundary:

| Year | Single-target candidates | Events initially classified as settled |
|---|---:|---:|
| 2014 | 69,598 | 61,979 |
| 2015 | 14,704 | 13,681 |
| 2016 | 611 | 501 |
| 2017 | 51 | 28 |

The initial 2015 counts are nonzero in every calendar month:

| Month | Events | Month | Events |
|---|---:|---|---:|
| 2015-01 | 3,102 | 2015-07 | 724 |
| 2015-02 | 1,054 | 2015-08 | 438 |
| 2015-03 | 2,959 | 2015-09 | 1,028 |
| 2015-04 | 1,543 | 2015-10 | 834 |
| 2015-05 | 768 | 2015-11 | 121 |
| 2015-06 | 1,008 | 2015-12 | 102 |

The corresponding 2016 monthly counts are `177, 44, 39, 65, 111, 23, 23,
6, 4, 4, 4, 1`. The [subsequent settlement investigation](../btc-settlement-end-20261215/README.md) shows why the counts after June 2016 cannot be used to date individual bets.

`Settlement-resolved` means that the target outpoint has a known, non-refund
settlement under the project's legacy-compatible extraction rule. It does
**not** mean that the wager's lucky number has been cryptographically
recomputed from a published secret.

### The account/off-chain transition was not a hard shutdown

The preserved 2015 official page explicitly documents two systems at the same
time:

1. an off-chain session game using a per-round server-roll and server-salt
   commitment plus a player-controlled client roll; and
2. the classic blockchain game using daily HMAC and position secrets.

Contemporary account discussions and the platform launch thread are preserved
under `raw/`. The evidence supports coexistence, not a single day in 2014 on
which all wagering moved off-chain. Individual account/session rolls are not
individual blockchain transactions; deposits and withdrawals remain on-chain.

### What was published for classic on-chain verification

The official fairness page archived on 2015-08-14 says:

- a daily secret hash was published in advance;
- near the end of a day, the next day's hash was also published;
- after a day had been over for at least 24 hours, the plaintext secret was
  released;
- both the HMAC secret key and the Positions secret key were published; and
- the lucky number depended on the daily secret, bet transaction ID, and bet
  output index.

The archived commitment file has only an HMAC hash through 2014-06-19. Starting
on **2014-06-20**, each row has both an HMAC hash and a Position hash. This is a
specific cryptographic protocol-upgrade boundary; it is not the account-system
launch date and not the end of classic betting.

### Verification coverage

The archived commitment file extends to 19 September 2014. The earlier series contains 794 dates from 17 April 2012 to 19 June 2014, with one missing disclosure on 4 June 2014. The [daily commitment table](../protocol/commitments.csv) records coverage. A missing disclosure limits independent checks of the draw. The observed payment can still establish the outcome when only one historical payment rule fits.

### When the service changed chains

The July scan counted 28 events in 2017 as settlements. Later tracing showed that the house pooled older outputs and moved the funds in June 2017. The [transaction records](../btc-settlement-end-20261215/sweeps.csv) distinguish those movements from payments to individual players. The first observed wager in the BCH sample dates to 7 September 2017 at 06:46:48 UTC. The BCH fork, the introduction of the account system and the first observed BCH wager are separate events.

## Sources

The [source list](sources.json) gives the links and digests for the archived documents. The saved [queries](queries.sql) describe the early scan.
