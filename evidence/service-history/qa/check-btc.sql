SET memory_limit='256MiB';
CREATE TEMP TABLE outpoints AS FROM 'history/qa/btc-outpoint-counts.csv';
CREATE TEMP TABLE before AS FROM 'history/qa/btc-previously-accepted.csv';
CREATE TEMP TABLE coverage AS FROM 'history/chain/coverage.csv';
CREATE TEMP TABLE clock AS FROM 'history/qa/btc-paired-clocks.csv';
CREATE TEMP TABLE hours AS FROM 'history/qa/btc-day-hour.csv';
CREATE TEMP TABLE transactions AS FROM 'history/qa/btc-transaction-agreement.csv';
CREATE TEMP TABLE addresses AS FROM 'history/chain/all-address-coverage.csv';
CREATE TEMP TABLE totals AS FROM 'history/chain/fullchain-totals.csv';
CREATE TEMP TABLE odd AS FROM 'history/qa/btc-holdout-totals.csv';
CREATE TEMP TABLE may AS FROM 'history/qa/btc-may-comparison.csv' WHERE cohort='original_comparison' AND NOT discovery;
CREATE TEMP TABLE operators AS FROM 'history/qa/btc-operator-examples.csv';
CREATE TEMP TABLE rules AS FROM read_csv('history/register/historical-rules.csv',all_varchar=true);

CREATE TEMP TABLE extra0 AS FROM 'history/qa/btc-population-bridge.csv';
CREATE TEMP TABLE extra1 AS FROM 'history/payouts/alternative.csv';
CREATE TEMP TABLE extra2 AS FROM 'history/protocol/coverage.csv';
CREATE TEMP TABLE extra3 AS FROM 'history/qa/btc-direct-arithmetic.csv';
CREATE TEMP TABLE extra4 AS FROM 'history/qa/btc-last-direct.csv';
CREATE TEMP TABLE assigned AS FROM 'history/qa/btc-three-way.csv';
CREATE TEMP TABLE reversed_btc AS FROM 'history/qa/btc-reversals.csv';
CREATE TEMP TABLE date_checks AS FROM 'history/qa/btc-date-pairs.csv';
CREATE TEMP TABLE changed_dates AS FROM 'history/qa/btc-reversal-dates.csv';
CREATE TEMP TABLE changed_keys AS FROM 'history/qa/btc-conflict-dates.csv';
CREATE TEMP TABLE swept AS FROM 'history/qa/btc-swept-losses.csv';
CREATE TEMP TABLE pooled AS FROM 'history/qa/btc-sweep-bridge.csv';
COPY (
 WITH checks(item,observed,comparison) AS (VALUES
 ('three-way evidence covers original sample',(SELECT sum(deposits) FROM assigned),(SELECT sum(payments) FROM before)),
 ('old labels and returns agree but rolls differ',
    (SELECT sum(deposits) FROM assigned WHERE comparison_status='same_binary' AND roll_comparison='opposes_return'),
    (SELECT sum(roll_disagrees) FROM before WHERE review='same_binary')),
 ('reversed keys',(SELECT count(DISTINCT(bet_txid,bet_vout)) FROM reversed_btc),
    (SELECT sum(deposits) FROM assigned WHERE comparison_status='opposite_binary')),
 ('identical reversal dates and values',(SELECT count(*) FROM reversed_btc a JOIN changed_dates b USING(bet_txid,bet_vout)
    WHERE row(a.earlier_win,a.payment_win,a.independent_win,a.threshold,a.chain_date,a.spend_date)
    IS NOT DISTINCT FROM row(b.earlier_win,b.payment_win,b.wager_win,b.threshold,b.chain_date,b.spend_date)),47),
 ('date comparison on original labels',(SELECT sum(payments) FROM date_checks WHERE cohort='reversal'),
    (SELECT count(*) FROM reversed_btc)),
 ('opposing rolls all at threshold 64000',
    (SELECT count(*) FROM reversed_btc WHERE roll_comparison='opposes_return' AND threshold=64000),
    (SELECT sum(roll_disagrees) FROM before WHERE review='opposite_binary')),
 ('day change for opposing rolls',(SELECT count(*) FROM changed_dates WHERE wager_win<>payment_win AND day_difference=1),
    (SELECT count(*) FROM reversed_btc WHERE roll_comparison='opposes_return')),
 ('ambiguous settlement date on reversal',(SELECT count(*) FROM changed_dates WHERE wager_win<>payment_win AND settlement_win IS NULL),
    (SELECT sum(original_conflict_unpaired) FROM date_checks WHERE cohort='reversal')),
 ('date comparison all binary',(SELECT sum(payments) FROM date_checks),(SELECT sum(payment_binary) FROM outpoints)),
 ('date comparison wager roll',(SELECT sum(wager_known) FROM date_checks),(SELECT sum(determinate) FROM hours)),
 ('paired dates partition',(SELECT sum(paired) FROM date_checks),
    (SELECT sum(both_agree+neither_agrees+wager_only+settlement_only) FROM date_checks)),
 ('equal UTC day with different binary flags',(SELECT sum(wager_only+settlement_only) FROM date_checks WHERE day_difference=0),0),
 ('date comparison conflict coverage',(SELECT sum(outputs) FROM changed_keys),(SELECT sum(conflicts) FROM hours)),
 ('conflicts explained by payment block date',(SELECT sum(settlement_agrees) FROM changed_keys),
    (SELECT sum(settlement_only) FROM date_checks)),
 ('individual sweep losses',(SELECT count(DISTINCT (bet_txid,bet_vout)) FROM swept),
    (SELECT sum(payments) FROM before WHERE review='consolidation')),
 ('sweep stake',(SELECT sum(sent) FROM swept),(SELECT sum(old_sats) FROM pooled)),
 ('all sweep payment transactions',(SELECT count(DISTINCT spend_hash) FROM pooled),10),
 ('linked payments among sweeps',(SELECT sum(linked_outputs) FROM pooled),0),
 ('swept inputs cross-check',(SELECT sum(targets) FROM pooled),(SELECT sum(payments) FROM outpoints WHERE linkage='consolidation')),
 ('all chain outputs',(SELECT sum(payments) FROM outpoints),(SELECT sum(deposits) FROM addresses)),
 ('all single outputs',(SELECT sum(payments) FROM outpoints WHERE cohort<>'multiple_target_outputs'),
       (SELECT sum(payments) FROM coverage WHERE inventory<>'archive_only')),
 ('original archive keys',(SELECT sum(payments) FROM coverage WHERE inventory<>'chain_only'),
       (SELECT sum(payments) FROM extra0)),
 ('old sample',(SELECT sum(payments) FROM before),4798048),
 ('previously accepted with new binary',(SELECT sum(payments) FROM before WHERE review IN ('same_binary','opposite_binary')),
       (SELECT sum(payments) FROM extra0 WHERE original IN ('win','loss') AND amount_status IN ('win_match','loss_match'))),
 ('earlier comparison',(SELECT sum(payments) FROM coverage WHERE eligibility='eligible'),
       (SELECT sum(payments) FROM extra1)),
 ('eligible independent references',(SELECT sum(resolved) FROM extra2 WHERE eligibility='eligible'),4672656),
 ('additional keys after replacing totals',(SELECT sum(payments) FROM totals)-18,
       (SELECT sum(payments) FROM outpoints WHERE cohort IN ('multiple_target_outputs','no_attributed_return','absent_from_archive'))),
 ('original label disagreements',(SELECT sum(payments) FROM before WHERE review='opposite_binary'),
       (SELECT count(*) FROM 'history/qa/btc-review.parquet' WHERE review='opposite_binary')),
 ('unspent',(SELECT sum(payments) FROM outpoints WHERE linkage='unspent'),(SELECT sum(unspent) FROM addresses)),
 ('sweep inputs',(SELECT sum(payments) FROM outpoints WHERE linkage='consolidation'),(SELECT sum(swept) FROM addresses)),
 ('returns checked by both clocks',(SELECT sum(payment_binary) FROM outpoints),(SELECT sum(binary_payments) FROM clock)),
 ('all directly assigned amounts',(SELECT sum(direct_amounts) FROM outpoints),
       (SELECT sum(direct_payments) FROM extra3 WHERE time_source='spend')),
 ('direct determinate rolls',(SELECT sum(determinate) FROM hours),(SELECT sum(outputs) FROM transactions)),
 ('conflicts by output',(SELECT sum(conflicts) FROM hours),(SELECT sum(conflicts) FROM outpoints)),
 ('conflicts by transaction',(SELECT sum(conflicts) FROM hours),(SELECT sum(conflicts) FROM transactions)),
 ('keyed disagreement records',(SELECT sum(conflicts) FROM hours),(SELECT count(*) FROM 'history/qa/btc-disagreements.parquet')),
 ('disagreement decomposition',(SELECT sum(conflicts) FROM hours),
       (SELECT sum(prior_also_computed_and_matches+both_disagree+prior_unavailable) FROM hours)),
 ('pre-index monotonicity',(SELECT sum(payment_order_violations) FROM transactions WHERE hash_only),0),
 ('post-endpoint direct payments',(SELECT sum(after_wager+after_spend) FROM addresses),0),
 ('targets with endpoint evidence',(SELECT count(DISTINCT address) FROM extra4),
       (SELECT count(DISTINCT betting_address) FROM rules WHERE chain='BTC' AND component='payout_candidate')),
 ('verified archive loss examples',(SELECT count(*) FROM operators WHERE individual_sats=5460 AND matches_wager_rule),2),
 ('newly reproduced May wins',(SELECT sum(newly_reproduced) FROM extra1 WHERE NOT discovery),
       (SELECT sum(only_alternative_win) FROM may WHERE time_source='spend')),
 ('May extra matches by type',(SELECT sum(alternative_matches-original_matches) FROM may WHERE time_source='spend'),
       (SELECT sum(only_alternative_win+only_alternative_loss-only_original) FROM may WHERE time_source='spend')),
 ('one-satoshi shortfalls',(SELECT sum(below_integer_bound) FROM odd WHERE time_source='wager'),
       (SELECT sum(one_sat_below) FROM extra3 WHERE time_source='wager' AND NOT discovery)),
 ('register identity',(SELECT count(*) FROM rules),(SELECT count(DISTINCT rule_id) FROM rules))
 )
 SELECT item,observed,comparison,checked(observed=comparison,item) AS passed FROM checks ORDER BY item
) TO 'history/qa/checked-btc.csv' (HEADER);
