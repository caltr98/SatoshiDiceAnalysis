-- Matched pairs use the same unique output under each clock, in the same partition.
CREATE TEMP VIEW pairs AS
 SELECT *,matches_wager_rule IS NOT NULL AND matches_spend_rule IS NOT NULL AS both_known
 FROM u WHERE direct AND payment_win IS NOT NULL;
COPY (
 SELECT cohort,discovery,count(*) AS binary_payments,
   countif(both_known) AS paired,
   countif(matches_wager_rule IS NULL AND matches_spend_rule IS NULL) AS neither_assigned,
   countif(matches_wager_rule IS NULL AND matches_spend_rule IS NOT NULL) AS spend_only_assigned,
   countif(matches_wager_rule IS NOT NULL AND matches_spend_rule IS NULL) AS wager_only_assigned,
   countif(both_known AND matches_wager_rule AND matches_spend_rule) AS both_reproduce,
   countif(both_known AND NOT matches_wager_rule AND NOT matches_spend_rule) AS both_fail,
   countif(both_known AND matches_wager_rule AND NOT matches_spend_rule) AS wager_only_reproduces,
   countif(both_known AND NOT matches_wager_rule AND matches_spend_rule) AS spend_only_reproduces,
   countif(both_known AND wager_rule<>spend_rule) AS clocks_differ
 FROM pairs GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-paired-clocks.csv' (HEADER);
COPY (
 SELECT cohort,discovery,threshold,wager_rule,spend_rule,matches_wager_rule,matches_spend_rule,
        count(*) AS payments,count(DISTINCT bet_txid) AS transactions,countif(payment_win=independent_win) AS same_roll,
        countif(payment_win<>independent_win) AS opposite_roll,min(bet_height) AS first_wager,max(bet_height) AS last_wager,
        min(spend_height) AS first_spend,max(spend_height) AS last_spend
 FROM pairs WHERE both_known AND (wager_rule<>spend_rule OR NOT matches_wager_rule OR NOT matches_spend_rule)
 GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-paired-exceptions.csv' (HEADER);
SELECT checked(sum(binary_payments)=6356405
  AND bool_and(binary_payments=paired+neither_assigned+spend_only_assigned+wager_only_assigned)
  AND bool_and(paired=both_reproduce+both_fail+wager_only_reproduces+spend_only_reproduces),
 'clock pair cells') FROM 'history/qa/btc-paired-clocks.csv';

COPY (
 SELECT time_source,cohort,discovery,rule_id,amount_status,original,old_win,payment_win,
    count(*) AS payments,countif(tested) AS timed,countif(tested AND (win OR loss)) AS matching_rule,
    countif(payment_win=independent_win) AS roll_agreement,countif(payment_win<>independent_win) AS roll_conflict,
    countif(old_win IS NOT NULL AND payment_win IS NOT NULL AND old_win::BOOLEAN<>payment_win) AS binary_differences,
    countif(payment_win IS NOT NULL AND (individual_sats*2>sent)<>payment_win) AS half_stake_differences
 FROM effects WHERE cohort IN ('original_individual','two_recipient_outputs') GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-original-labels.csv' (HEADER);

COPY (
 SELECT cohort,discovery,bet_txid,bet_vout,threshold,bet_height,spend_height,archive_sats,individual_sats,
        sent,old_win,payment_win,amount_status,independent_win,wager_rule,spend_rule,matches_wager_rule,matches_spend_rule
 FROM effects WHERE time_source='wager' AND (cohort='two_recipient_outputs' OR
  (old_win IS NOT NULL AND payment_win IS NOT NULL AND old_win::BOOLEAN<>payment_win))
 ORDER BY bet_height,bet_txid,bet_vout
) TO 'history/qa/btc-binary-changes.csv' (HEADER);
