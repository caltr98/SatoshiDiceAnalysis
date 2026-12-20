CREATE OR REPLACE TEMP VIEW ledger AS FROM 'ledger/BTC.parquet';
COPY (SELECT cohort, multi,status,executed,count(*) outputs,count(y) classified,countif(y) wins,
 countif(old_y IS NOT NULL) old_count,countif(old_y<>y) flipped,countif(independent_win IS NOT NULL) rolls,
 countif(roll_conflict) disagreements,countif(primary_match) timed_match,countif(not primary_match) timed_mismatch,
 sum(d) AS submitted_sats,sum(b) AS played_sats,sum(p) AS ordinary_sats,sum(net) AS result_sats
 FROM ledger GROUP BY ALL ORDER BY ALL) TO 'qa/BTC-population.csv' (HEADER);
COPY (SELECT era,primary_support,secondary_rule,primary_match,secondary_match,linkage,discovery,
 count(*) deposits,count(y) decided,countif(y) wins,countif(roll_conflict) disagreements,
 countif(diagnostic_lower_bound<>payment_win) lower_errors,countif(diagnostic_half<>payment_win) half_errors,
 countif(gross_floor-fee<>sched_win AND payment_win) binary64_differences,
 countif(old_y<>payment_win) opposite,countif(independent_win=payment_win) confirmed,
 countif(payment_win IS DISTINCT FROM (p=sched_win)) win_residuals,
 countif(NOT payment_win AND p<>sched_loss) loss_residuals,
 countif(era='BTC-3a' AND p IN (btc3_win,btc3_loss)) original_may_matches
 FROM ledger WHERE executed GROUP BY ALL ORDER BY ALL) TO 'qa/BTC-payments.csv' (HEADER);
COPY (SELECT old_y, status, payment_win, independent_win, y, count(*) wagers,sum(old_net) former_net,
 sum(net) new_net FROM ledger GROUP BY ALL ORDER BY ALL) TO 'qa/BTC-changes.csv' (HEADER);
COPY (SELECT status, primary_support,roll_status, year(chain_date) AS yr,
 (chain_date::DATE=spend_date::DATE) AS same_date, count(*) deposits,
 countif(independent_win IS NOT NULL) comparable,countif(roll_conflict) disagreements,
 countif(roll_conflict AND old_id IS NOT NULL) prior_disagreements,
 countif(y) decided_wins, countif(payment_win) payment_wins,countif(independent_win) roll_wins
 FROM ledger WHERE executed GROUP BY ALL ORDER BY ALL) TO 'qa/BTC-roll-comparison.csv' (HEADER);
SELECT checked(count(*)=6421710 AND count(DISTINCT (bet_txid,bet_vout))=6421710
 AND count(DISTINCT game)=27 AND countif(multi)=1497385 AND countif(cohort='absent_from_archive')=93761
 AND countif(status='consolidation')=1044 AND countif(status='consolidation' AND old_id IS NOT NULL)=169
 AND countif(old_id IS NOT NULL)=4798048 AND countif(d<>old_stake)=0
 AND countif(roll_conflict)=15289 AND countif(roll_conflict AND y IS NOT NULL)=0
 AND countif(roll_status='days_disagree' AND independent_win IS NOT NULL)=0,
 'BTC all census population and source checks') FROM ledger;
SELECT checked(count(DISTINCT payout_txid)=count(*) AND min(chain_date::DATE)=DATE '2012-04-21'
 AND max(chain_date::DATE)=DATE '2016-06-04' AND max(h)=414702 AND max(payout_height)=414707
 AND countif(p<=0 OR b<=0 OR b<>d OR p-b<>net OR net<>cash_net OR (y IS NULL AND NOT roll_conflict))=0
 AND countif(era='BTC-2' AND threshold=1 AND p=sched_loss)=122
 AND countif(primary_match AND payment_win AND p<>sched_win)=0
 AND countif(primary_match AND NOT payment_win AND p<>sched_loss)=0
 AND countif(primary_match AND payment_win AND p=sched_loss)=0
 AND countif(primary_match AND NOT payment_win AND p=sched_win)=0,
 'BTC unique settled outputs, endpoint, amounts, and formula') FROM ledger WHERE executed;
