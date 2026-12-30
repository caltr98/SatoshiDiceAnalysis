-- One rolling unit may cover multiple target outputs under the original protocol.
-- Use only comparable direct payments. Keep the two eras distinct.
COPY (
 WITH by_tx AS (
   SELECT bet_txid,discovery,n_target>1 AS multi,chain_date<DATE '2013-01-03' AS hash_only,
    count(*) AS comparable,countif(payment_win<>independent_win) AS conflicts,
    min(threshold) FILTER(payment_win) AS lowest_win,max(threshold) FILTER(NOT payment_win) AS highest_loss,
    min(threshold) FILTER(independent_win) AS lowest_roll_win,
    max(threshold) FILTER(NOT independent_win) AS highest_roll_loss
   FROM u WHERE direct AND payment_win IS NOT NULL AND independent_win IS NOT NULL GROUP BY ALL
 )
 SELECT discovery,multi,hash_only,sum(comparable) AS outputs,count(*) AS transactions,
        countif(comparable>1) AS multiple_comparable,sum(conflicts) AS conflicts,
        countif(conflicts>0) AS transactions_in_conflict,countif(conflicts=comparable) AS all_outputs_conflict,
        countif(lowest_win<=highest_loss) AS payment_order_violations,
        countif(lowest_roll_win<=highest_roll_loss) AS roll_order_violations
 FROM by_tx GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-transaction-agreement.csv' (HEADER);
SELECT checked(sum(outputs)=6184837 AND sum(conflicts)=15289 AND
  sum(roll_order_violations) FILTER(hash_only)=0,'shared draw monotonicity and coverage')
 FROM 'history/qa/btc-transaction-agreement.csv';

COPY (
 SELECT cohort,discovery,threshold,address,
   CASE WHEN sent<100000 THEN 'below_100000' WHEN sent<1000000 THEN '100000_to_999999'
        ELSE 'at_least_1000000' END AS band,
   wager_rule,amount_status,count(*) AS payments,sum(sent) AS sent_sats,sum(individual_sats) AS direct_sats,
   countif(matches_wager_rule) AS amount_match,countif(NOT matches_wager_rule) AS amount_mismatch,
   countif(payment_win=independent_win) AS roll_agreement,countif(payment_win<>independent_win) AS roll_conflict,
   min(bet_height) AS first_wager,max(bet_height) AS last_wager
 FROM u GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-chain-stakes.csv' (HEADER);

COPY (
 SELECT cohort,discovery,threshold,chain_date::DATE AS utc_day,bet_height,amount_status,
        count(*) AS n,countif(sent=individual_sats) AS principal,countif(matches_wager_rule) AS matches
 FROM u WHERE (threshold=64000 AND chain_date::DATE BETWEEN DATE '2012-06-22' AND DATE '2012-07-14')
     OR (chain_date::DATE=DATE '2012-12-02' AND sent BETWEEN 100000 AND 999999)
 GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-notice-checks.csv' (HEADER);
SELECT checked(sum(payments)=6421710,'stake bands') FROM 'history/qa/btc-chain-stakes.csv';
