# Payment reconstruction source map

These are the historical payment classification sources used upstream of the matching inputs. The files retain the directory names, table names and resource settings of their respective stages. They are provided for inspection. Do not execute them against the published aggregate CSVs. The private extracts, raw archives, address graph, price tables, earlier settlement tables, rule registers and DuckDB build environment are separate dependencies.

## Bitcoin

The input grain is a betting outpoint. Under `audit/`, [payouts.hpp](audit/payouts.hpp) supplies payment arithmetic and [history/payouts/](audit/history/payouts/) tests eligible stake, amount and threshold observations against historical schedules. The C++ programs use the DuckDB C header and a matching DuckDB library. The earlier `outcomes.parquet`, payment recipients and prices are private inputs. The payment masks and additional schedule comparisons supply the [register](audit/history/register/). The register requires observed transfer data and the earlier comparison fields. The alignment and clock programs reconstruct the historical schedule from the register. A wager can have one identifiable outcome even if several schedules fit its payment.

[bin/btc](bin/btc) gives the order of the final SQL stages under [src](src/). The runner supplies the DuckDB session, the historical payment arithmetic and the assertion macro. The first stages extend the previously inferred clocks to the requested heights and check them at existing heights, then attach terms, archived menus and the prior event crosswalk. [btc-ledger.sql](src/btc-ledger.sql) classifies outpoints and [btc-qa.sql](src/btc-qa.sql) checks them. An inconsistent recomputed outcome does not displace a uniquely identified payment outcome. The code here takes the historical comparison fields as inputs. See [the source register](../../../../service-history/) and [public payment totals](../../../../payment-classification/).

## Bitcoin Cash

[Input views](cash/input.sql) link candidate outpoints, confirmed spends, game records, receivers and first-input clusters. The legacy candidate extract identifies deposits with one betting output. It counts spenders and outputs and totals the settlement payments to the candidate wallet. The eligibility screen excludes missing, unconfirmed and incomplete spends, documented minimum violations and ambiguous allocations. See [the direct audit](../bch/).

The archive and request queries identify transactions and addresses to project with [scan.sql](cash/scan.sql). The private projection includes confirmed transactions through block 980,113. The preceding graph, transfer archive and first-input crosswalk feed [base.sql](cash/base.sql), [previous.sql](cash/previous.sql) and [claims.sql](cash/claims.sql). [physical.sql](cash/physical.sql) reconciles output identities, checks the recipient and reserves payments already attributed to another game.

After the coverage checks, the single-output stages run in this order.

1. `withheld.sql`, `separate.sql` and `zeros.sql` identify payments and competing claims. The search starts at the deposit block and ends at the tip, with no shorter delay cutoff. A source attributed to the house, the amount, the recipient and uniqueness of the claim all matter.
2. `ordinary.sql`, `diagnostics.sql` and `single.sql` run together. They distinguish evidence of play from the amount of an ordinary prize. The same wallet may have several deposits settled in one transaction.
3. `multi.sql`, `finance.sql`, `checks.sql` and `check-final.sql` combine and audit the earlier ledger. That intermediate population differs from the current journal ledger.
4. [below-posted.sql](patch/below-posted.sql) is the archived split of 365 reduced wins. The [current attribution](../../code/src/attribution.sql) and [ledger](../../code/src/ledger.sql) stages then use the updated payment evidence, restore unsupported multi-output losses to unresolved status and distinguish extra transfers from ordinary payouts. See [the incremental rebuild](../../code/REPRODUCE.md) for all required links and stages.

The public [verification queries](../README.md) work without access to these histories. They test cross-table agreement, which cannot establish the true outcome of an individual unrecorded game.
