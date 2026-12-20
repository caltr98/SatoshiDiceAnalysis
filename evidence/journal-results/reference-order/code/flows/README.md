# Figure 1 and net allocation bounds

The aggregate results accompany Figure 1. Transaction extracts stay private.

## Scope and evidence

Use the proportional haircut method and the frozen chains through BTC block 478558 and BCH block 980113. The source categories use the prior reviewed labels, addressing conventions and cluster identities. Rebuild the two panels from individual accepted stakes and ordinary payout outpoints. Fees, unspent payouts, refunds and extra transfers are excluded from the destination denominator. Count a physical outpoint once, and group the payout components by first spending transaction before allocation. Prior BTC payout outpoints spent on BCH can contribute to BCH funding.

The baseline ledger and original transaction extracts live in ../previous. The revised inputs are in ../ledger and ../payments. BTC uses the same physical files in both ledgers. Rebuilding the prior 39 figure categories matched the saved estimates to within 0.03125 satoshi. The later payment decisions do not alter any transaction inputs on BTC. Both versions of the BCH ledger have exactly the same known stakes, ordinary positive prize amounts and corresponding outpoints. The unresolved version has ten fewer accepted bets in one fewer transaction.

## Bounds

For a transaction with total inputs T, focus amount F and value C in a category, the proportional estimate equals FC/T. The smallest possible assignment to the category equals max(0,F+C−T) and the largest equals min(F,C). On the funding side the focus is the known stake and the denominator is constant.

For a first spend with fee K the focus is the sum of ordinary payout components in the inputs. Let x be the amount sent to the destination of interest and y the amount sent to all other nonfee outputs. The overall share is the sum of x divided by the sum of x+y. Its minimum is attained by filling other outputs up to min(F,T−K−C), then fees, then the destination. Its maximum fills the destination up to min(F,C), then fees, then other outputs. These assignments simultaneously minimize x and maximize y, or the reverse. Include spends with no matching category in the denominator. The denominators at these bounds may differ. The bounds hold separately for each category, conditional on the ledger and labels. They measure feasible allocations and have no sampling interpretation.

## Reproduction

Run from this directory. The private source trees must be available. The analysis uses DuckDB with two threads and a 4 GB database limit. The two projected Parquet scans use two file workers. The shared lock is ../../heavy.lock.

1. Run bash run.sh previous BTC and bash run.sh previous BCH. The full category and amount checks are in reproduce.sql. To verify the original BTC aggregates directly against the previous transaction data, run stage.py verify_btc.sql audit.sql after copying the original BTC CSVs to revised/. Check first that the BTC event and ledger files in ../ledger are identical to the files in ../previous/ledger.
2. Run stage.py assess.sql followed by trace.py. The scan omits empty Parquet files. It reads hashes and parent hashes first, then reads the inputs and outputs of matched row groups. Run stage.py nominated.sql and nominated.py for the five additional claimed transaction hashes.
3. Run stage.py coverage_extra.sql mapping.sql screen_extra.sql variants.sql. The transaction trace expands only the coverage missing from the old analysis. The 2,256 additional addresses all map to one existing cluster each.
4. Run bash run.sh revised BCH then stage.py combine.sql verify_ledger.sql. The original measurements are in previous/. The revised panels, category-specific bounds, bridge totals and figure source are in revised/. The command for Python stages is flock -x ../../heavy.lock ../../../py/bin/python -Bu stage.py followed by the named SQL files. Use the same interpreter and lock for standalone Parquet scans.
5. The synthetic integer checks run via ../../../py/bin/python -B test_bounds.py. In revised, use MPLCONFIGDIR="$PWD"/mpl ../../../../py/bin/python -B verify_figure.py to regenerate and check the one-page figure. The original journal design is scaled uniformly for a standalone 12 pt minimum. The PNG is a preview from the same Matplotlib canvas.

## Checks

The calculation tests per-transaction balance, payout keys, first spends, mixed outputs and exact recipient mappings. audit.sql recomputes both SatoshiDice categories independently and reconstructs the fee assignments attaining the two net bounds. The integer satoshi endpoints must match exactly. Floating-point category sums must agree within one satoshi. Endpoint checks also cover transactions where all output value is consumed in fees.

The revised BCH calculation took 62.40 s including lock waits, peak process RSS 4,234,108 KiB. The projected spend scan took 98.16 s and peaked at 1,401,136 KiB. The separate nominated transaction check took 27.14 s and peaked at 720,308 KiB. The first SQL parse failed on an unquoted alias and an empty Parquet shard caused an Arrow fault before output. Both issues were corrected and the successful runs completed from the beginning.

## Ledger verification

The outpoint bridge in revised/BCH_ledger_bridge.csv compares the previous and as-wins ledgers. All 4,504,944 keys reconciled. The 4,477,242 rows outside the correction groups kept the same execution, outcome, stake, prize and net fields. The 13,144 unsupported losses were removed. The 14,507 newly recovered regular wins and 40 documented wins with recovered payments added 476.27622891 BCH in ordinary prizes. Of the 41 documented wins, one still has no verified payment. The 26 additional transfers totaled 1.38625 BCH and remain outside the ordinary-prize total. The ten off-schedule cases contributed 0.020595 BCH to net transfers in the as-wins ledger and nothing to either Figure 1 denominator in either ledger.
