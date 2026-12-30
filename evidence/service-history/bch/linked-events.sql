-- Some archived rows lack a refund field. The collector supplies zero when checking
-- exact stake equality. Retain the original absence for archive-only observations.
CREATE MACRO differs(l,r) AS l IS NOT NULL AND r IS NOT NULL AND l<>r;
CREATE VIEW paired AS
 SELECT a.*,m.multiplier,m.rule_status,c.game_status AS cached_status,c.source_set AS cached_source,
 p.ordinary_txid,p.ordinary_block,p.attributable_sats,p.resolution_status AS physical_status,
 p.physical_payout_txid,p.payout_vout,p.paid_bet_txid,p.paid_bet_vout,p.player_script AS tail_player_script,
 p.game_id AS tail_game_id,
 c.game_id AS prior_game_id,c.operator_threshold AS prior_threshold,c.roll AS prior_roll,
 c.operator_win AS prior_win,c.reported_bet_sats AS prior_bet,c.regular_payout_sats AS prior_payout,
 c.refund_sats AS prior_refund,c.overmax AS prior_overmax,c.payout_txid_claim AS prior_claim,
 c.game_status='recorded' AND a.matched_operator AND (
    differs(c.game_id,a.game_id) OR differs(c.operator_threshold,a.operator_threshold)
    OR differs(c.roll,a.roll) OR differs(c.operator_win,a.operator_win)
    OR differs(c.reported_bet_sats,a.operator_bet_sats) OR differs(c.regular_payout_sats,a.operator_payout_sats)
    OR differs(c.refund_sats,a.operator_refund_sats) OR differs(c.overmax,a.operator_overmax)
    OR differs(c.payout_txid_claim,a.payout_txid_claim)) AS cache_conflict,
 NOT a.matched_operator AND coalesce(c.game_status='recorded',false) AS cache_only,
 a.source='archive' AND c.game_id IS NOT NULL AND c.refund_sats IS NULL AND a.operator_refund_sats=0 AS archive_zero
 FROM indexed a JOIN menus m ON a.regime=m.regime AND a.base58_address=m.address AND a.rule_threshold=m.rule_threshold
 LEFT JOIN cached c USING(bet_txid,bet_vout)
 LEFT JOIN physical p ON a.bet_txid=p.bet_txid AND a.bet_vout=p.bet_vout AND a.block_height=p.block_height
 AND a.base58_address=p.base58_address AND a.stake_sats=p.stake_sats AND a.target_outputs=p.target_outputs;

CREATE VIEW multiple AS
 SELECT bet_txid,bet_vout,block_height,block_timestamp AS block_time,base58_address AS address,
 stake_sats AS sent_sats,target_outputs,'multiple_target_outputs' AS disposition,regime,rule_threshold,
 multiplier,rule_status,coalesce(cached_status,'no_cached_game') AS cached_status,
 cached_source,classification AS linked_class,processed AS linked_processed,source AS linked_source,
 api_status,api_matches,coverage AS transaction_coverage,issues,matched_operator,
 record_conflict,reused_game_id,coalesce(cache_conflict,false) AS cache_conflict,
 if(cache_only,prior_game_id,game_id) AS game_id,if(cache_only,prior_threshold,operator_threshold) AS operator_threshold,
 if(cache_only,prior_roll,roll) AS roll,if(cache_only,prior_win,operator_win) AS operator_win,
 if(cache_only,prior_bet,operator_bet_sats) AS reported_bet_sats,
 if(cache_only,prior_payout,operator_payout_sats) AS reported_regular_sats,
 if(cache_only OR archive_zero,prior_refund,operator_refund_sats) AS reported_refund_sats,
 if(cache_only,prior_overmax,operator_overmax) AS overmax,operator_error,
 if(cache_only,prior_claim,payout_txid_claim) AS payout_txid_claim,player_address,standard_payout_sats,
 processed OR cache_only AS available,ordinary_txid AS settlement_txid,ordinary_block AS settlement_block_height,
 attributable_sats,physical_status,physical_payout_txid,payout_vout,paid_bet_txid,paid_bet_vout,
 tail_player_script,tail_game_id,if(cache_only,prior_claim,payout_txid_claim)=ordinary_txid AS claim_matches_txid
 FROM paired;

CREATE VIEW single AS
 SELECT bet_txid,bet_vout,block_height,block_time,address,sent_sats,target_outputs,disposition,
 regime,rule_threshold,multiplier,rule_status,game_status AS cached_status,source_set AS cached_source,
 game_id,operator_threshold,roll,operator_win,reported_bet_sats,regular_payout_sats AS reported_regular_sats,
 refund_sats AS reported_refund_sats,overmax,operator_error,payout_txid_claim,
 game_status='recorded' AS available,ledger_win,batch_size,settlement_txid,settlement_block_height,
 direct_sats,separate_txid,separate_height,separate_sats,attributable_sats,claim_matches_txid,
 prize_txid,prize_sats,prize_height,reimbursement_txid
 FROM previous WHERE target_outputs=1;
CREATE VIEW all_keys AS FROM single UNION ALL BY NAME FROM multiple;

CREATE VIEW evidence AS
 SELECT d.*,x.game_id IS NOT NULL AS reused_across_sources,
 d.available AND NOT coalesce(d.cache_conflict,false) AND x.game_id IS NULL AS recorded,
 CASE WHEN x.game_id IS NOT NULL OR d.cache_conflict OR d.linked_class='conflict' THEN 'conflict'
      WHEN recorded AND d.linked_processed AND d.cached_status='recorded' THEN 'both'
      WHEN recorded AND d.linked_processed THEN 'linked_only'
      WHEN recorded THEN 'cache_only'
      ELSE coalesce(d.linked_class,d.cached_status) END AS evidence_status,
 p.prize_txid AS announced_prize_txid,r.reimbursement_vout,r.reimbursement_height,r.reimbursement_sats
 FROM all_keys d LEFT JOIN cross_reuse x USING(game_id)
 LEFT JOIN late_returns r USING(bet_txid,bet_vout,game_id,reimbursement_txid)
 LEFT JOIN prize_claims p USING(game_id);

-- Reported gaps include records held for review. Only reconciled games contribute
-- to the played, regular payout and excess totals. A later payment stays distinct.
CREATE VIEW amounts AS
 SELECT * EXCLUDE(available), sent_sats-reported_bet_sats AS reported_excess_sats,
 reported_excess_sats-reported_refund_sats AS reported_gap_sats,
 CASE WHEN recorded THEN reported_bet_sats END AS played_sats,
 CASE WHEN recorded THEN reported_regular_sats END AS regular_payout_sats,
 sent_sats-played_sats AS excess_sats,
 CASE WHEN excess_sats=0 THEN 0 WHEN recorded THEN reported_refund_sats END AS excess_returned_sats,
 excess_sats-excess_returned_sats AS unreturned_at_play_sats,
 regular_payout_sats+excess_returned_sats AS claimed_total_sats,
 claimed_total_sats=attributable_sats AS claim_matches_return,
 unreturned_at_play_sats-reimbursement_sats AS remaining_after_reimbursement_sats,
 CASE WHEN recorded THEN if(operator_win,played_sats::HUGEINT*(multiplier*100)::HUGEINT,0) END AS hundredths,
 CASE WHEN recorded THEN if(operator_win,trunc(played_sats::DOUBLE*multiplier::DOUBLE)::BIGINT,0) END AS binary_sats
 FROM evidence;

COPY (SELECT * EXCLUDE(hundredths),(hundredths//100)::BIGINT AS predicted_floor_sats,
 regular_payout_sats-(hundredths//100)::BIGINT AS floor_residual_sats,
 regular_payout_sats=(hundredths+50)//100 AS nearest_matches,
 regular_payout_sats=(hundredths+99)//100 AS ceiling_matches,
 regular_payout_sats=binary_sats AS binary_matches FROM amounts)
 TO 'history/bch/linked-outpoints.parquet' (FORMAT PARQUET);
