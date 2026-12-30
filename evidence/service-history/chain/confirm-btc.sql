-- Disentangle the three forms of evidence for the original cohort. Do not select a final label.
CREATE TEMP VIEW current_btc AS FROM 'history/chain/btc-outpoints.parquet';
CREATE TEMP TABLE earlier_btc AS
 SELECT bet_txid,bet_vout,old_win::BOOLEAN AS earlier_win FROM 'btc-evidence-complete.parquet' WHERE old_win IS NOT NULL
 UNION ALL SELECT bet_txid,bet_vout,old_win::BOOLEAN FROM 'history/chain/other-original.parquet' WHERE old_win IS NOT NULL;
CREATE TEMP TABLE comparison AS
 SELECT e.*,u.threshold,u.address,u.sent,u.bet_height,u.chain_date,u.spend_hash,u.spend_height,u.spend_date,
    u.linkage,u.cohort,u.amount_status,u.individual_sats,u.payment_win,u.independent_win,
    u.matches_wager_rule,u.matches_spend_rule,
    CASE WHEN payment_win IS NULL THEN amount_status
         WHEN payment_win=earlier_win THEN 'same_binary' ELSE 'opposite_binary' END AS comparison_status,
    CASE WHEN payment_win IS NULL THEN 'no_binary_return'
         WHEN independent_win IS NULL THEN 'no_determinate_roll'
         WHEN payment_win=independent_win THEN 'supports_return' ELSE 'opposes_return' END AS roll_comparison
 FROM earlier_btc e JOIN current_btc u USING(bet_txid,bet_vout);
SELECT checked(count(*)=4798048 AND count(DISTINCT(bet_txid,bet_vout))=4798048
 AND countif(comparison_status='opposite_binary')=47 AND countif(comparison_status='same_binary')=4795896
 AND countif(comparison_status='consolidation' AND NOT earlier_win)=169,
 'independent previous population and exclusions') FROM comparison;
CREATE TEMP TABLE from_census AS
 SELECT comparison_status AS review,earlier_win::INT AS old_win,count(*) AS payments,
    countif(payment_win) AS amount_wins,countif(NOT payment_win) AS amount_losses,
    countif(payment_win=independent_win) AS corroborated,countif(payment_win<>independent_win) AS roll_disagrees,
    countif(matches_wager_rule) AS wager_clock_match,countif(matches_spend_rule) AS spend_clock_match
 FROM comparison GROUP BY ALL;
CREATE TEMP TABLE previous_summary AS FROM 'history/qa/btc-previously-accepted.csv';
SELECT checked(count(*)=0,'all previous label aggregates reproduced') FROM (
  (FROM from_census EXCEPT ALL FROM previous_summary) UNION ALL (FROM previous_summary EXCEPT ALL FROM from_census));
COPY (
 SELECT comparison_status,earlier_win,payment_win,independent_win,roll_comparison,
  threshold,address,cohort,linkage,matches_wager_rule,matches_spend_rule,count(*) AS deposits,
  sum(sent) AS deposited_sats,sum(individual_sats) AS directly_returned_sats,
  min(bet_height) AS first_deposit,max(bet_height) AS last_deposit
 FROM comparison GROUP BY ALL ORDER BY ALL
) TO 'history/qa/btc-three-way.csv' (HEADER);

COPY (
 SELECT bet_txid,bet_vout,threshold,address,earlier_win,payment_win,independent_win,roll_comparison,
   bet_height,chain_date,sent,spend_hash,spend_height,spend_date,individual_sats,linkage,cohort,
   matches_wager_rule,matches_spend_rule
 FROM comparison WHERE comparison_status='opposite_binary' ORDER BY bet_height,bet_txid,bet_vout
) TO 'history/qa/btc-reversals.csv' (HEADER);
CREATE TEMP TABLE old_sweeps AS
 SELECT spend_hash,count(*) AS old_losses, sum(sent) AS old_sats,min(bet_height) AS first_old_deposit,
   max(bet_height) AS last_old_deposit
 FROM comparison WHERE linkage='consolidation' AND NOT earlier_win GROUP BY spend_hash;
CREATE TEMP TABLE raw_sweeps AS
 SELECT spend_hash,spend_height,spend_date,count(*) AS targets,countif(n_target=1) AS singles,
    countif(n_target>1) AS multiple,sum(sent) AS received_sats,count(individual_sats) AS linked_outputs
 FROM current_btc WHERE linkage='consolidation' GROUP BY ALL;
CREATE TEMP TABLE merged_sweeps AS
 SELECT s.*,p.outputs,p.target_inputs,p.input_sats,coalesce(o.old_losses,0) AS old_losses,
    coalesce(o.old_sats,0) AS old_sats,o.first_old_deposit,o.last_old_deposit
 FROM raw_sweeps s JOIN 'sweeps.csv' p ON p.spend=s.spend_hash AND p.height=s.spend_height
 LEFT JOIN old_sweeps o ON o.spend_hash=s.spend_hash;
SELECT checked(count(*)=10 AND count(DISTINCT spend_hash)=10 AND sum(old_losses)=169 AND
 sum(singles)=325 AND sum(multiple)=719 AND sum(linked_outputs)=0 AND bool_and(targets=target_inputs AND received_sats=input_sats),
 'independent reconciliation of the ten pooled payments') FROM merged_sweeps;
COPY (FROM merged_sweeps ORDER BY spend_height,spend_hash) TO 'history/qa/btc-sweep-bridge.csv' (HEADER);
COPY (
 SELECT bet_txid,bet_vout,threshold,address,bet_height,chain_date,sent,spend_hash,spend_height,spend_date
 FROM comparison WHERE linkage='consolidation' ORDER BY bet_height,bet_txid,bet_vout
) TO 'history/qa/btc-swept-losses.csv' (HEADER);
-- Keep the last individual wager and payout separate. A later receipt need not be a new wager.
SELECT checked(max(bet_height)=414702 AND max(spend_height)=414707
 AND countif(bet_height=414702 AND spend_height=414707 AND sent=10915276 AND individual_sats=14589894)=1,
 'last directly attributable deposit and spend') FROM current_btc WHERE direct;
SELECT checked(count(*)=118 AND countif(spend_hash IS NOT NULL)=0,'unspent after the last individual settlement')
 FROM current_btc WHERE bet_height>414702 AND linkage<>'consolidation';
