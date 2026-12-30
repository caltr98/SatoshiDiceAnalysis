CREATE VIEW data AS FROM 'history/bch/bch-outpoints.parquet';
COPY (SELECT column_name,column_type FROM (DESCRIBE data)) TO 'history/bch/bch-schema.csv' (HEADER);
COPY (FROM snapshots ORDER BY captured,address) TO 'history/bch/bch-menu.csv' (HEADER);
COPY (FROM epochs ORDER BY valid_from_height,address) TO 'history/bch/bch-epochs.csv' (HEADER);
COPY (FROM transitions ORDER BY last_old_block_height) TO 'history/bch/bch-transitions.csv' (HEADER);
COPY (FROM notices ORDER BY posted_or_observed,url) TO 'history/bch/bch-notices.csv' (HEADER);
COPY (SELECT disposition,game_status,rule_status,source_set,count(*) AS outpoints,sum(sent_sats) AS gross,
 count(played_sats) AS played_known,sum(played_sats) AS played,sum(regular_payout_sats) AS reported_regular,
 count(refund_sats) AS refund_known,sum(refund_sats) AS reported_refund,sum(excess_sats) AS excess,
 sum(unreturned_excess_sats) AS excess_not_returned_at_play,sum(prize_sats) AS documented_bonus,
 countif(threshold_matches=false) AS threshold_disagreements,countif(outcome_matches=false) AS outcome_disagreements,
 count(claim_matches_return) AS checked_returns,countif(claim_matches_return=false) AS return_disagreements,
 countif(claim_matches_txid=false) AS claim_txid_disagreements
 FROM data GROUP BY ALL ORDER BY ALL) TO 'history/bch/bch-coverage.csv' (HEADER);
COPY (SELECT address,regime,rule_status,rule_threshold,multiplier,disposition,count(*) AS outputs,
 min(block_height) AS first_block,max(block_height) AS last_block,count(ledger_win) AS ledger_wagers,
 count(played_sats) AS recorded_games,countif(overmax) AS above_maximum,
 countif(operator_error IS NOT NULL) AS errors,sum(sent_sats) AS sent_sats,sum(played_sats) AS played_sats,
 countif(address_rule_match=false) AS remapped,countif(ledger_win) AS ledger_wins
 FROM data GROUP BY ALL ORDER BY ALL) TO 'history/bch/bch-periods.csv' (HEADER);
COPY (SELECT block_time::DATE AS block_date,address,regime,disposition,count(*) AS outputs,
 sum(sent_sats) AS sent_sats,count(played_sats) AS recorded_games,sum(played_sats) AS played_sats,
 countif(overmax) AS above_maximum,countif(floor_residual_sats=0) AS floor_matches,
 count(floor_residual_sats) AS compared
 FROM data GROUP BY ALL ORDER BY ALL) TO 'history/bch/bch-daily.csv' (HEADER);
COPY (SELECT address,regime,comparison_source,comparison_win,disposition,count(*) AS compared,
 countif(floor_residual_sats=0) AS floor_matches,countif(nearest_matches) AS nearest_matches,
 countif(ceiling_matches) AS ceiling_matches,countif(binary_matches) AS binary_matches,
 countif(floor_residual_sats<>0 AND NOT (nearest_matches OR ceiling_matches OR binary_matches)) AS unexplained,
 min(floor_residual_sats) AS smallest_residual,max(floor_residual_sats) AS largest_residual
 FROM data WHERE comparison_source IS NOT NULL GROUP BY ALL ORDER BY ALL)
 TO 'history/bch/bch-payouts.csv' (HEADER);
COPY (SELECT bet_txid,bet_vout,disposition,block_height,address,regime,rule_threshold,
 game_id,game_time,operator_threshold,roll,operator_win,game_status,operator_error,overmax,
 sent_sats,reported_bet_sats,played_sats,regular_payout_sats,refund_sats,excess_sats,unreturned_excess_sats,
 claimed_total_sats,attributable_sats,batch_size,claim_matches_return,reimbursement_txid,reimbursement_sats,
 prize_txid,prize_sats,prize_height,source_set,comparison_source,comparison_win,multiplier,
 predicted_floor_sats,floor_residual_sats,claim_matches_txid,outcome_matches,threshold_matches
 FROM data WHERE overmax OR operator_error IS NOT NULL OR prize_sats IS NOT NULL OR excess_sats>0
 OR game_status IN ('invalid_outcome','conflict','amount_conflict') OR threshold_matches=false
 OR outcome_matches=false OR claim_matches_return=false OR claim_matches_txid=false OR clock_conflict
 OR floor_residual_sats<>0
 ORDER BY game_time,game_id,bet_txid,bet_vout) TO 'history/bch/bch-exceptions.csv' (HEADER);
COPY (SELECT bet_txid,bet_vout,block_height,block_time,address,game_id,regime,rule_status,
 address_rule_match,rule_threshold,multiplier,operator_threshold,candidate_thresholds,candidate_regimes
 FROM data WHERE rule_status<>'exact_height_epoch' ORDER BY block_height,bet_txid,bet_vout)
 TO 'history/bch/bch-overrides.csv' (HEADER);

CREATE TEMP TABLE batches AS
 SELECT c.wallet_id,c.payout_txid,count(*) AS wagers,max(c.same_actor_settlement_bets) AS expected,
 min(c.payout_sats) AS paid_sats,max(c.payout_sats) AS highest_sats,count(d.claimed_total_sats) AS identified,
 sum(CASE WHEN d.separate_txid IS NULL THEN d.claimed_total_sats ELSE 0 END) AS known_ordinary_sats
 FROM candidates c JOIN data d USING(bet_txid,bet_vout)
 WHERE c.same_actor_settlement_bets>1 GROUP BY c.wallet_id,c.payout_txid;
COPY (SELECT *, CASE WHEN identified=wagers AND wagers=expected AND paid_sats=highest_sats
 THEN known_ordinary_sats=paid_sats END AS agrees FROM batches ORDER BY wallet_id,payout_txid)
 TO 'history/bch/bch-batches.csv' (HEADER);

-- Check all locally available links for the later payment. There is no full local raw chain for 2020.
COPY (SELECT r.txid,r.url,
 (SELECT count(*) FROM deposits WHERE payout_txid=r.txid OR bet_txid=r.txid) AS deposit_or_spend,
 (SELECT count(*) FROM separate WHERE payout_txid=r.txid) AS separate,
 (SELECT count(*) FROM direct WHERE source_txid=r.txid) AS reused_outputs,
 (SELECT count(*) FROM games WHERE payout_txid_claim=r.txid OR bet_txid=r.txid) AS game_links
 FROM reimbursement r) TO 'history/bch/bch-reimbursement.csv' (HEADER);
COPY (SELECT g.* FROM games g ANTI JOIN data d USING(bet_txid,bet_vout) ORDER BY game_id)
 TO 'history/bch/bch-unmatched.csv' (HEADER);
COPY (SELECT evidence,count(*) AS rows,count(DISTINCT (bet_txid,bet_vout)) AS outpoints,
 count(DISTINCT game_id) AS games,count(refund_sats) AS refund_present FROM records GROUP BY ALL ORDER BY evidence)
 TO 'history/bch/bch-sources.csv' (HEADER);
