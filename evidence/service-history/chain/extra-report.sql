CREATE VIEW facts AS FROM 'history/chain/fullchain-evidence.parquet';
SELECT checked(count(*)=1591303 AND count(DISTINCT(bet_txid,bet_vout))=1591303 AND count(individual_sats)=1576663
  AND countif(cohort='two_recipient_outputs')=18
  AND countif(link_status='consolidation' AND payment_win IS NOT NULL)=0
  AND countif(payment_win IS NOT NULL AND (requested_n<>1 OR target_vins<>1 OR individual_sats IS NULL))=0
  AND countif(independent_win IS NOT NULL AND roll_status NOT IN ('days_agree','block_day'))=0
  AND countif(roll NOT BETWEEN 0 AND 65535 OR prev_roll NOT BETWEEN 0 AND 65535)=0
  AND countif(sent>0 AND individual_sats>0 AND win_expanded IS NULL)=0,
  'H13 keys, amounts, exclusions and independent rolls') FROM facts;

COPY (
 SELECT cohort,threshold,discovery,payment_class,link_status,
   count(*) AS payments,count(DISTINCT bet_txid) AS transactions,sum(sent) AS sent_sats,sum(individual_sats) AS returned_sats,
   countif(win_floor>0) AS win_floor,countif(win_expanded>0) AS win_expanded,countif(win_simple>0) AS win_simple,
   countif(win_nearest>0) AS win_nearest,countif(win_ceiling>0) AS win_ceiling,countif(win_bound>0) AS win_bound,
   countif(loss_floor>0) AS loss_floor,countif(loss_trunc>0) AS loss_trunc,
   countif(refund>0) AS principal_like,countif(independent_win) AS roll_wins,
   countif(NOT independent_win) AS roll_losses,countif(independent_win IS NULL) AS missing_reference,
   countif(payment_win=independent_win) AS agree,countif(payment_win<>independent_win) AS disagree,
   countif(match_wager_clock) AS wager_clock_match,countif(match_spend_clock) AS spend_clock_match,
   countif(match_wager_clock IS NULL) AS missing_wager_clock,countif(match_spend_clock IS NULL) AS missing_spend_clock,
   min(bet_height) AS first_bet,max(bet_height) AS last_bet,max(spend_height) AS last_spend
 FROM facts GROUP BY ALL ORDER BY cohort,threshold,discovery DESC,payment_class,link_status
) TO 'history/chain/fullchain-summary.csv' (HEADER);

COPY (
 SELECT cohort,discovery,wager_rule,wager_support,threshold,count(*) AS payments,
   count(payment_win) AS binary_amounts,countif(payment_class='refund_like') AS principal_like,
   countif(payment_class='unexplained') AS unexplained,
   countif(payment_win AND match_wager_clock) AS win_match, countif(NOT payment_win AND match_wager_clock) AS loss_match,
   countif(payment_win IS NOT NULL AND NOT match_wager_clock) AS rule_conflicts,
   countif(payment_win IS NOT NULL AND match_wager_clock IS NULL) AS no_local_rule,
   countif(independent_win) AS independent_wins,countif(NOT independent_win) AS independent_losses,
   countif(payment_win=independent_win) AS agree,countif(payment_win<>independent_win) AS disagree
 FROM facts GROUP BY ALL ORDER BY cohort,discovery DESC,wager_rule,threshold,wager_support
) TO 'history/chain/fullchain-periods.csv' (HEADER);

COPY (
 SELECT cohort,bet_txid,bet_vout,bet_height,chain_date,threshold,spend_hash,spend_height,link_status,
   sent,archive_payout,individual_sats,other_sats,payment_class,independent_win,win_expanded,loss_trunc,refund,
   wager_rule,wager_support,match_wager_clock
 FROM facts WHERE cohort IN ('no_attributed_return','two_recipient_outputs') OR payment_class='unexplained'
 OR spend_hash IN ('d6d115f6cd6f20b5643b474ac3e78b2e6bc8537330f230a8bfbcb1e64548b8d4',
                   '7d3c3f7a2a05465ffbc3b93c46993cad36dc9ebf9bfccf93d2f668f4e1d89f21')
 ORDER BY cohort,bet_height,bet_txid,bet_vout
) TO 'history/chain/fullchain-examples.csv' (HEADER);

COPY (
 SELECT cohort,count(*) AS payments,count(DISTINCT bet_txid) AS transactions,
   count(individual_sats) AS individual_returns,countif(payment_win) AS matching_wins,countif(NOT payment_win) AS matching_losses,
   countif(payment_class='refund_like') AS refund_like,countif(payment_class='ambiguous') AS ambiguous,
   countif(payment_class='unexplained') AS unmatched,countif(payment_class='unspent') AS unspent,
   countif(payment_class='consolidation') AS swept,
   countif(payment_win IS NOT NULL AND match_wager_clock) AS consistent_rule,
   countif(payment_win IS NOT NULL AND NOT match_wager_clock) AS rule_conflict,
   countif(payment_win IS NOT NULL AND match_wager_clock IS NULL) AS clock_unavailable,
   countif(payment_win=independent_win) AS agree,countif(payment_win<>independent_win) AS disagree
 FROM facts GROUP BY ALL ORDER BY cohort
) TO 'history/chain/fullchain-totals.csv' (HEADER);
